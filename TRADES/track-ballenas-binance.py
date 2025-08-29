import asyncio
import csv
import json
import warnings
import websockets
from datetime import datetime, timezone, timedelta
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

# Almacén de transacciones
spot_trades = []
futures_trades = []
MAX_TIME = timedelta(days=7)  # Límite de 7 días
CSV_FILE = "whale_trades.csv"

def clean_old_trades(trades_list):
    """Elimina operaciones fuera del rango de 7 días."""
    now = datetime.now(timezone.utc)
    return [trade for trade in trades_list if now - trade['timestamp'] <= MAX_TIME]

def save_to_csv(trades_list):
    """Guarda las transacciones en un archivo CSV ordenadas por fecha y hora."""
    trades_list.sort(key=lambda x: x['timestamp'])
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "symbol", "price", "quantity", "value", "side"])
        for trade in trades_list:
            writer.writerow([
                trade['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                trade['symbol'],
                trade['price'],
                trade['quantity'],
                trade['value'],
                trade['side']
            ])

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
                    is_buy = not data_json["m"]
                    ts = data_json["T"] / 1000  # milisegundos
                    timestamp_utc = datetime.fromtimestamp(ts, tz=timezone.utc)

                    trade = {
                        "timestamp": timestamp_utc,
                        "symbol": data_json['s'],
                        "price": price,
                        "quantity": quantity,
                        "value": trade_value_usdt,
                        "side": "BUY" if is_buy else "SELL"
                    }

                    global spot_trades
                    spot_trades.append(trade)
                    spot_trades = clean_old_trades(spot_trades)
                    save_to_csv(spot_trades + futures_trades)

                    color = Fore.GREEN + Style.BRIGHT if is_buy else Fore.RED + Style.BRIGHT
                    print(
                        color +
                        f"[SPOT - {trade['side']}] {trade['timestamp']} - "
                        f"Símbolo: {trade['symbol']} | Price: {trade['price']} | "
                        f"Quantity: {trade['quantity']} | Valor (USDT): {trade['value']:.2f}"
                    )

            except websockets.exceptions.ConnectionClosed:
                break
            except Exception as e:
                print(Fore.RED + f"Error en spot_listener: {e}")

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
                    is_buy = not data_json["m"]
                    ts = data_json["T"] / 1000
                    timestamp_utc = datetime.fromtimestamp(ts, tz=timezone.utc)

                    trade = {
                        "timestamp": timestamp_utc,
                        "symbol": data_json['s'],
                        "price": price,
                        "quantity": quantity,
                        "value": trade_value_usdt,
                        "side": "BUY" if is_buy else "SELL"
                    }

                    global futures_trades
                    futures_trades.append(trade)
                    futures_trades = clean_old_trades(futures_trades)
                    save_to_csv(spot_trades + futures_trades)

                    color = Fore.CYAN + Style.BRIGHT if is_buy else Fore.MAGENTA + Style.BRIGHT
                    print(
                        color +
                        f"[FUTURES - {trade['side']}] {trade['timestamp']} - "
                        f"Símbolo: {trade['symbol']} | Price: {trade['price']} | "
                        f"Quantity: {trade['quantity']} | Valor (USDT): {trade['value']:.2f}"
                    )

            except websockets.exceptions.ConnectionClosed:
                break
            except Exception as e:
                print(Fore.RED + f"Error en futures_listener: {e}")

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
