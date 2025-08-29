import asyncio
import json
import warnings
import websockets
from datetime import datetime, timezone
from colorama import init, Fore, Style

# Ignorar DeprecationWarning (y otros) si así lo deseas
warnings.filterwarnings("ignore", category=DeprecationWarning)

# Inicializamos colorama
init(autoreset=True)

WHALE_THRESHOLD_USD = 100000

SYMBOL_SPOT = "btcusdt"
SYMBOL_FUTURES = "btcusdt"

BINANCE_SPOT_WSS = f"wss://stream.binance.com:9443/ws/{SYMBOL_SPOT}@trade"
BINANCE_FUTURES_WSS = f"wss://fstream.binance.com/ws/{SYMBOL_FUTURES}@trade"

async def spot_listener():
    print(Fore.YELLOW + f"Conectando al WebSocket de Spot: {BINANCE_SPOT_WSS}")
    async with websockets.connect(BINANCE_SPOT_WSS) as ws:
        while True:
            try:
                data = await ws.recv()
                data_json = json.loads(data)

                price = float(data_json["p"])
                quantity = float(data_json["q"])
                trade_value_usdt = price * quantity

                if trade_value_usdt >= WHALE_THRESHOLD_USD:
                    # m = True => SELL, m = False => BUY
                    is_buy = not data_json["m"]
                    
                    # Reemplazar utcfromtimestamp por fromtimestamp con timezone
                    ts = data_json["T"] / 1000  # milisegundos
                    timestamp_utc = datetime.fromtimestamp(ts, tz=timezone.utc)
                    timestamp_str = timestamp_utc.strftime('%Y-%m-%d %H:%M:%S')

                    if is_buy:
                        color = Fore.GREEN + Style.BRIGHT
                        side_str = "BUY"
                    else:
                        color = Fore.RED + Style.BRIGHT
                        side_str = "SELL"

                    print(
                        color +
                        f"[SPOT - {side_str}] {timestamp_str} - Símbolo: {data_json['s']} | "
                        f"Price: {price} | Quantity: {quantity} | "
                        f"Valor (USDT): {trade_value_usdt:.2f}"
                    )

            except websockets.exceptions.ConnectionClosed:
                break
            except:
                pass

async def futures_listener():
    print(Fore.YELLOW + f"Conectando al WebSocket de Futuros: {BINANCE_FUTURES_WSS}")
    async with websockets.connect(BINANCE_FUTURES_WSS) as ws:
        while True:
            try:
                data = await ws.recv()
                data_json = json.loads(data)

                price = float(data_json["p"])
                quantity = float(data_json["q"])
                trade_value_usdt = price * quantity

                if trade_value_usdt >= WHALE_THRESHOLD_USD:
                    # m = True => SELL, m = False => BUY
                    is_buy = not data_json["m"]

                    ts = data_json["T"] / 1000
                    timestamp_utc = datetime.fromtimestamp(ts, tz=timezone.utc)
                    timestamp_str = timestamp_utc.strftime('%Y-%m-%d %H:%M:%S')

                    if is_buy:
                        color = Fore.CYAN + Style.BRIGHT
                        side_str = "BUY"
                    else:
                        color = Fore.MAGENTA + Style.BRIGHT
                        side_str = "SELL"

                    print(
                        color +
                        f"[FUTURES - {side_str}] {timestamp_str} - Símbolo: {data_json['s']} | "
                        f"Price: {price} | Quantity: {quantity} | "
                        f"Valor (USDT): {trade_value_usdt:.2f}"
                    )

            except websockets.exceptions.ConnectionClosed:
                break
            except:
                pass

async def main():
    await asyncio.gather(
        spot_listener(),
        futures_listener()
    )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
