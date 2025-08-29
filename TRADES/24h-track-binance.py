import hmac
import hashlib
import requests
import csv
from datetime import datetime, timezone, timedelta

# Configuración
BASE_URL_SPOT = "https://api.binance.com/api/v3/historicalTrades"
BASE_URL_FUTURES = "https://fapi.binance.com/fapi/v1/aggTrades"
SYMBOL = "BTCUSDT"
WHALE_THRESHOLD_USD = 100000
API_KEY = "JeIxUtKzSccxdQD6OVGAr1F9ZI8tpHS5pWzFYL8cpoMT6NZxbx3QP1JNH6iwzymN"  # Reemplaza con tu clave API
CSV_FILE = "whale_trades_24h.csv"
LIMIT = 1000

def get_recent_trades(base_url, symbol, start_time, futures=False):
    """Obtiene operaciones recientes desde un tiempo especificado."""
    headers = {"X-MBX-APIKEY": API_KEY}
    params = {"symbol": symbol, "limit": LIMIT}
    all_trades = []

    while True:
        response = requests.get(base_url, headers=headers, params=params)
        response.raise_for_status()
        trades = response.json()

        if not trades:  # Si la lista está vacía, salir del bucle
            break

        # Filtrar operaciones relevantes
        if futures:
            filtered_trades = [
                {
                    "timestamp": datetime.fromtimestamp(trade["T"] / 1000, tz=timezone.utc),
                    "symbol": symbol,
                    "price": float(trade["p"]),
                    "quantity": float(trade["q"]),
                    "value": float(trade["p"]) * float(trade["q"]),
                    "side": "SELL" if trade["m"] else "BUY"
                }
                for trade in trades
                if datetime.fromtimestamp(trade["T"] / 1000, tz=timezone.utc) >= start_time
                and float(trade["p"]) * float(trade["q"]) >= WHALE_THRESHOLD_USD
            ]
        else:
            filtered_trades = [
                {
                    "timestamp": datetime.fromtimestamp(trade["time"] / 1000, tz=timezone.utc),
                    "symbol": symbol,
                    "price": float(trade["price"]),
                    "quantity": float(trade["qty"]),
                    "value": float(trade["price"]) * float(trade["qty"]),
                    "side": "SELL" if trade["isBuyerMaker"] else "BUY"
                }
                for trade in trades
                if datetime.fromtimestamp(trade["time"] / 1000, tz=timezone.utc) >= start_time
                and float(trade["price"]) * float(trade["qty"]) >= WHALE_THRESHOLD_USD
            ]

        all_trades.extend(filtered_trades)

        # Salir si no hay más datos o alcanzamos el inicio del periodo
        last_trade_time = datetime.fromtimestamp(
            trades[-1]["T"] / 1000 if futures else trades[-1]["time"] / 1000, tz=timezone.utc
        )
        if len(trades) < LIMIT or last_trade_time < start_time:
            break

        # Usar el último trade ID para la siguiente solicitud
        params["fromId"] = trades[-1]["a"] if futures else trades[-1]["id"] + 1

    return all_trades

def save_to_csv(trades, filename):
    """Guarda las transacciones en un archivo CSV ordenadas por fecha y hora."""
    trades.sort(key=lambda x: x['timestamp'])
    with open(filename, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "symbol", "price", "quantity", "value", "side"])
        for trade in trades:
            writer.writerow([
                trade['timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
                trade['symbol'],
                trade['price'],
                trade['quantity'],
                trade['value'],
                trade['side']
            ])

if __name__ == "__main__":
    try:
        # Calcular el tiempo de 24 horas atrás
        start_time = datetime.now(timezone.utc) - timedelta(hours=24)

        print("Obteniendo operaciones spot...")
        spot_trades = get_recent_trades(BASE_URL_SPOT, SYMBOL, start_time)

        print("Obteniendo operaciones de futuros...")
        futures_trades = get_recent_trades(BASE_URL_FUTURES, SYMBOL, start_time, futures=True)

        # Combinar y guardar en CSV
        all_trades = spot_trades + futures_trades
        save_to_csv(all_trades, CSV_FILE)

        print(f"Operaciones guardadas en {CSV_FILE}")

    except Exception as e:
        print(f"Error: {e}")
