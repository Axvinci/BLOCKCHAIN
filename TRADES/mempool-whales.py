import asyncio
import aiohttp
from colorama import init, Fore, Style

init(autoreset=True)

API_BASE = "https://mempool.space/api"
SATOSHIS_PER_BTC = 100_000_000

# Umbral de 1 BTC en satoshis
BTC_THRESHOLD_SATS = SATOSHIS_PER_BTC

# Paleta de colores para los 10 bloques (en el orden solicitado)
BLOCK_COLORS = [
    Fore.YELLOW,         # 1. Amarillo
    Fore.GREEN,          # 2. Verde
    Fore.BLUE,           # 3. Azul
    Fore.RED,            # 4. Rojo
    Fore.LIGHTBLACK_EX,  # 5. Marrón (aprox)
    Fore.LIGHTYELLOW_EX, # 6. Naranja (aprox)
    Fore.MAGENTA,        # 7. Magenta
    Fore.CYAN,           # 8. Cyan
    Fore.WHITE,          # 9. Blanco
    Fore.LIGHTMAGENTA_EX # 10. Rosa (aprox)
]

async def fetch_text(session, url: str) -> str:
    """
    Hace una petición GET a 'url' y retorna la respuesta como texto.
    """
    async with session.get(url) as resp:
        return await resp.text()

async def fetch_json(session, url: str):
    """
    Hace una petición GET a 'url' y retorna la respuesta parseada como JSON.
    """
    async with session.get(url) as resp:
        return await resp.json()

def sum_vout_outputs(tx_data: dict) -> int:
    """
    Suma todos los valores de 'vout' (en satoshis) y retorna el total.
    """
    total_sats = 0
    vouts = tx_data.get("vout", [])
    for vout in vouts:
        val = vout.get("value", 0)
        total_sats += val
    return total_sats

def extract_addresses(tx_data: dict) -> list:
    """
    Extrae una lista de direcciones (strings) encontradas en las salidas (vout).
    Algunas salidas pueden no tener 'address'.
    """
    addresses = []
    for vout in tx_data.get("vout", []):
        script_pub_key = vout.get("scriptPubKey", {})
        # mempool.space a veces expone 'address' directamente o en 'addresses'
        if "address" in script_pub_key:
            addresses.append(script_pub_key["address"])
        elif "addresses" in script_pub_key:
            # A veces es una lista con 1 o varias direcciones
            for addr in script_pub_key["addresses"]:
                addresses.append(addr)
    return addresses

async def process_block(session, block_height: int, block_hash: str, block_index: int):
    """
    - Descarga las transacciones de un bloque dado.
    - Imprime en color 'BLOCK_COLORS[block_index]' todas las TX con vout > 1 BTC,
      junto con las direcciones de salida.
    """
    color = BLOCK_COLORS[block_index]
    print(color + Style.BRIGHT + f"\n=== Bloque #{block_height} ({block_hash}) ===")

    # Descargar todas las transacciones del bloque
    block_txs_url = f"{API_BASE}/block/{block_hash}/txs"
    try:
        txs = await fetch_json(session, block_txs_url)
    except Exception as e:
        print(color + f"Error descargando transacciones del bloque: {e}")
        return

    count_big = 0
    for tx in txs:
        total_sats = sum_vout_outputs(tx)
        if total_sats >= BTC_THRESHOLD_SATS:
            # Es una TX con outputs mayores a 1 BTC
            txid = tx.get("txid", "")
            total_btc = total_sats / SATOSHIS_PER_BTC

            # Extraer direcciones
            addrs = extract_addresses(tx)
            addrs_str = ", ".join(addrs) if addrs else "(sin direcciones reconocibles)"

            print(color + f" - TXID: {txid}")
            print(color + f"   Total Salidas: {total_btc:.2f} BTC")
            print(color + f"   Direcciones: {addrs_str}\n")
            count_big += 1

    if count_big == 0:
        print(color + "  (No hubo transacciones > 1 BTC en este bloque)")

async def main():
    async with aiohttp.ClientSession() as session:
        # 1) Obtener la altura del bloque tip
        tip_height_str = await fetch_text(session, f"{API_BASE}/blocks/tip/height")
        tip_height = int(tip_height_str.strip())

        # 2) Para cada uno de los últimos 10 bloques:
        for i in range(10):
            # Bloque actual a procesar
            block_height = tip_height - i
            # Obtener el hash de ese bloque
            block_hash = await fetch_text(session, f"{API_BASE}/block-height/{block_height}")
            block_hash = block_hash.strip()

            # Procesar e imprimir las TX > 1 BTC
            await process_block(session, block_height, block_hash, i)

if __name__ == "__main__":
    import asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print(Fore.RED + "\nScript interrumpido manualmente (Ctrl + C).")
