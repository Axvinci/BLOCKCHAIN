# Celda 1: Importaciones necesarias
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import json


# Celda 2: Clase para obtener datos de DEX
class DexDataFetcher:
    def __init__(self):
        self.session = requests.Session()
        
    def get_token_info(self, contract_address):
        """
        Obtiene información detallada del token y sus pares
        """
        url = f"https://api.dexscreener.com/latest/dex/tokens/{contract_address}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            
            if 'pairs' in data:
                pairs_info = []
                for pair in data['pairs']:
                    pair_info = {
                        'dex': pair['dexId'],
                        'dex_version': pair.get('version', 'N/A'),
                        'chain': pair['chainId'],
                        'base_token': {
                            'symbol': pair['baseToken']['symbol'],
                            'address': pair['baseToken']['address']
                        },
                        'quote_token': {
                            'symbol': pair['quoteToken']['symbol'],
                            'address': pair['quoteToken']['address']
                        },
                        'pair_address': pair['pairAddress'],
                        'liquidity_usd': float(pair['liquidity']['usd']),
                        'volume_24h': float(pair['volume']['h24']),
                        'price_usd': float(pair['priceUsd'])
                    }
                    pairs_info.append(pair_info)
                
                # Ordenamos por liquidez
                pairs_info.sort(key=lambda x: x['liquidity_usd'], reverse=True)
                return pairs_info
            return None
            
        except Exception as e:
            print(f"Error obteniendo información del token: {e}")
            return None
    
    def get_pair_data(self, pair_info):
        """
        Obtiene datos actualizados de un par específico
        """
        try:
            url = f"https://api.dexscreener.com/latest/dex/pairs/{pair_info['chain']}/{pair_info['pair_address']}"
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            
            if 'pair' in data:
                return {
                    'price': float(data['pair']['priceUsd']),
                    'volume': float(data['pair']['volume']['h24']),
                    'timestamp': datetime.now()
                }
            return None
            
        except Exception as e:
            print(f"Error obteniendo datos del par: {e}")
            return None

# Celda 3: Clase principal del bot
class TradingBot:
    def __init__(self, contract_address):
        self.contract_address = contract_address
        self.data_fetcher = DexDataFetcher()
        self.pairs_info = None
        self.best_pair = None
        self.price_data = pd.DataFrame()
        self.last_signal = None
        self.last_signal_price = None
        
    def initialize(self):
        """
        Inicializa el bot y selecciona el mejor par
        """
        print("Obteniendo información de pares...")
        self.pairs_info = self.data_fetcher.get_token_info(self.contract_address)
        
        if not self.pairs_info:
            print("No se encontraron pares válidos")
            return False
            
        print("\nPares encontrados:")
        for pair in self.pairs_info:
            print(f"\nDEX: {pair['dex']}")
            print(f"Par: {pair['base_token']['symbol']}/{pair['quote_token']['symbol']}")
            print(f"Versión DEX: {pair['dex_version']}")
            print(f"Chain: {pair['chain']}")
            print(f"Liquidez: ${pair['liquidity_usd']:,.2f}")
            print(f"Volumen 24h: ${pair['volume_24h']:,.2f}")
            print(f"Precio: ${pair['price_usd']:.8f}")
        
        # Seleccionamos el par con mayor liquidez
        self.best_pair = self.pairs_info[0]
        print(f"\nUtilizando el par con mayor liquidez:")
        print(f"DEX: {self.best_pair['dex']}")
        print(f"Par: {self.best_pair['base_token']['symbol']}/{self.best_pair['quote_token']['symbol']}")
        
        return True
    
    def update_price_data(self):
        """
        Actualiza los datos de precio
        """
        if not self.best_pair:
            return False
            
        data = self.data_fetcher.get_pair_data(self.best_pair)
        if data:
            new_data = pd.DataFrame([data])
            self.price_data = pd.concat([self.price_data, new_data])
            # Mantenemos solo los últimos 100 registros
            self.price_data = self.price_data.tail(100)
            return True
        return False
    
    def calculate_indicators(self):
        """
        Calcula los indicadores técnicos
        """
        if len(self.price_data) > 0:
            self.price_data['ema7'] = self.price_data['price'].ewm(span=7, adjust=False).mean()
            self.price_data['ema25'] = self.price_data['price'].ewm(span=25, adjust=False).mean()
            
    def check_signals(self):
        """
        Verifica señales de trading
        """
        if len(self.price_data) < 2:
            return None
            
        current = self.price_data.iloc[-1]
        previous = self.price_data.iloc[-2]
        
        current_cross = current['ema7'] > current['ema25']
        previous_cross = previous['ema7'] > previous['ema25']
        
        if current_cross and not previous_cross:
            return 'BUY'
        elif not current_cross and previous_cross:
            return 'SELL'
        return None
    
    def format_signal_message(self, signal_type, data):
        """
        Formatea el mensaje de señal
        """
        price = data['price']
        ema7 = data['ema7']
        ema25 = data['ema25']
        ema_diff_pct = abs(ema7 - ema25) / ema25 * 100
        
        pnl_text = ""
        if self.last_signal_price and signal_type != self.last_signal:
            pnl = ((price - self.last_signal_price) / self.last_signal_price * 100)
            if self.last_signal == "SELL":
                pnl = -pnl
            pnl_text = f"\nP&L: {pnl:.2f}%"
        
        message = (
            f"¡SEÑAL DE {signal_type}!\n"
            f"Par: {self.best_pair['base_token']['symbol']}/{self.best_pair['quote_token']['symbol']}\n"
            f"DEX: {self.best_pair['dex']}\n"
            f"Precio: ${price:.8f}\n"
            f"EMA7: {ema7:.8f}\n"
            f"EMA25: {ema25:.8f}\n"
            f"Diferencia EMAs: {ema_diff_pct:.2f}%\n"
            f"Liquidez: ${self.best_pair['liquidity_usd']:,.2f}\n"
            f"Volumen 24h: ${self.best_pair['volume_24h']:,.2f}"
            f"{pnl_text}\n"
            f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        return message
    
    def run_monitor(self, duration_minutes=60, update_interval=60):
        """
        Ejecuta el monitoreo continuo
        """
        if not self.initialize():
            return
        
        print(f"\nIniciando monitoreo de {self.best_pair['base_token']['symbol']}/{self.best_pair['quote_token']['symbol']}")
        end_time = datetime.now() + timedelta(minutes=duration_minutes)
        
        while datetime.now() < end_time:
            try:
                if self.update_price_data():
                    self.calculate_indicators()
                    current_data = self.price_data.iloc[-1]
                    
                    print(f"\nÚltima actualización: {datetime.now()}")
                    print(f"Precio: ${current_data['price']:.8f}")
                    print(f"EMA7: {current_data['ema7']:.8f}")
                    print(f"EMA25: {current_data['ema25']:.8f}")
                    
                    signal = self.check_signals()
                    if signal and signal != self.last_signal:
                        message = self.format_signal_message(signal, current_data)
                        print(f"\n{message}")
                        
                        self.last_signal = signal
                        self.last_signal_price = current_data['price']
                
                time.sleep(update_interval)
                
            except Exception as e:
                print(f"Error en el monitoreo: {e}")
                time.sleep(update_interval)


# Celda 4: Función para ejecutar el bot
def run_trading_bot(contract_address, duration_minutes=60, update_interval=60):
    """
    Ejecuta el bot de trading con la configuración especificada
    
    Args:
        contract_address (str): Dirección del contrato del token
        duration_minutes (int): Duración del monitoreo en minutos
        update_interval (int): Intervalo entre actualizaciones en segundos
    """
    bot = TradingBot(contract_address)
    bot.run_monitor(
        duration_minutes=duration_minutes,
        update_interval=update_interval
    )
    return bot


# Celda 5: Ejecutar el bot
CONTRACT_ADDRESS = "0x62d0a8458ed7719fdaf978fe5929c6d342b0bfce"
bot = run_trading_bot(
    contract_address=CONTRACT_ADDRESS,
    duration_minutes=60,  # Monitoreo por 60 minutos
    update_interval=3    # Actualización cada 60 segundos
)