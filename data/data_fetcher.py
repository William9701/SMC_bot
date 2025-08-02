# forex_prediction_model/data/data_fetcher.py

import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import pytz
import os
import sys

# Add the project root to the sys.path to allow imports from config
script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, os.pardir))
sys.path.append(project_root)

from data.config import MT5_LOGIN, MT5_PASSWORD, MT5_SERVER

# Helper dictionary to map MT5 timeframe constants to readable names
MT5_TIMEFRAME_NAMES = {
    mt5.TIMEFRAME_M1: "M1",
    mt5.TIMEFRAME_M2: "M2",
    mt5.TIMEFRAME_M3: "M3",
    mt5.TIMEFRAME_M4: "M4",
    mt5.TIMEFRAME_M5: "M5",
    mt5.TIMEFRAME_M6: "M6",
    mt5.TIMEFRAME_M10: "M10",
    mt5.TIMEFRAME_M12: "M12",
    mt5.TIMEFRAME_M15: "M15",
    mt5.TIMEFRAME_M20: "M20",
    mt5.TIMEFRAME_M30: "M30",
    mt5.TIMEFRAME_H1: "H1",
    mt5.TIMEFRAME_H2: "H2",
    mt5.TIMEFRAME_H3: "H3",
    mt5.TIMEFRAME_H4: "H4",
    mt5.TIMEFRAME_H6: "H6",
    mt5.TIMEFRAME_H8: "H8",
    mt5.TIMEFRAME_H12: "H12",
    mt5.TIMEFRAME_D1: "D1",
    mt5.TIMEFRAME_W1: "W1",
    mt5.TIMEFRAME_MN1: "MN1",
}

def _get_timeframe_name(timeframe_code):
    """Helper to get a readable name for an MT5 timeframe code."""
    return MT5_TIMEFRAME_NAMES.get(timeframe_code, f"UNKNOWN_TF_{timeframe_code}")

class MT5DataFetcher:
    """
    Handles fetching historical OHLCV data from MetaTrader 5 terminal.
    Encapsulates MT5 initialization, data retrieval, and shutdown.
    """
    def __init__(self):
        self.mt5_initialized = False

    def initialize_mt5(self) -> bool:
        """
        Initializes MetaTrader5 connection and logs in using credentials from config.py.
        Returns True if successful, False otherwise.
        """
        if self.mt5_initialized:
            print("MT5 already initialized.")
            return True
        
        if not mt5.initialize(login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
            print(f"Failed to initialize or login to MT5: {mt5.last_error()}")
            self.mt5_initialized = False
            return False
        
        print("MT5 initialized successfully.")
        self.mt5_initialized = True
        return True

    def shutdown_mt5(self):
        """Shuts down MetaTrader5 connection."""
        if self.mt5_initialized:
            mt5.shutdown()
            print("MT5 connection shut down.")
            self.mt5_initialized = False
        else:
            print("MT5 not initialized, nothing to shut down.")

    def get_symbol_data(self, symbol: str, timeframe, num_candles: int) -> pd.DataFrame:
        """
        Simplified method to get data for a single symbol and timeframe.
        This is a wrapper around fetch_data() for easier use in main.py.
        
        Args:
            symbol (str): The trading symbol (e.g., "EURUSD").
            timeframe: The MT5 timeframe constant (e.g., mt5.TIMEFRAME_H1).
            num_candles (int): Number of latest candles to retrieve.
        
        Returns:
            pd.DataFrame: DataFrame containing historical OHLCV data or None if failed.
        """
        try:
            return self.fetch_data(symbol=symbol, timeframe=timeframe, num_candles=num_candles)
        except Exception as e:
            print(f"Error in get_symbol_data for {symbol}: {e}")
            return None

    def fetch_data(self, symbol: str, timeframe, num_candles: int = None, start_date: datetime = None, end_date: datetime = None) -> pd.DataFrame:
        """
        Fetches historical data for a given symbol and timeframe.
        Can specify either num_candles (latest N candles) or a date range.

        Args:
            symbol (str): The trading symbol (e.g., "EURUSD").
            timeframe: The MT5 timeframe constant (e.g., mt5.TIMEFRAME_M30).
            num_candles (int, optional): Number of latest candles to retrieve.
            start_date (datetime, optional): Start date for historical data.
            end_date (datetime, optional): End date for historical data.

        Returns:
            pd.DataFrame: DataFrame containing historical OHLCV data.
                          Index is datetime, columns are 'open', 'high', 'low', 'close', 'tick_volume', 'spread', 'real_volume'.
                          Returns empty DataFrame on failure.
        """
        print(f"data_fetcher.py:Fetching data for {symbol} {_get_timeframe_name(timeframe)}")
        if not self.mt5_initialized:
            print("MT5 is not initialized. Please call initialize_mt5() first.")
            return pd.DataFrame()

        if not mt5.symbol_select(symbol, True):
            print(f"Failed to select symbol {symbol}")
            return pd.DataFrame()

        rates = None
        if num_candles:
            rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, num_candles)
        elif start_date and end_date:
            # Ensure dates are timezone-aware and UTC for MT5 copy_rates_range
            if start_date.tzinfo is None:
                start_date = pytz.utc.localize(start_date)
            if end_date.tzinfo is None:
                end_date = pytz.utc.localize(end_date)
                
            utc_from = start_date.astimezone(pytz.utc)
            utc_to = end_date.astimezone(pytz.utc)
            rates = mt5.copy_rates_range(symbol, timeframe, utc_from, utc_to)
        else:
            print("Error: Either num_candles or start_date/end_date range must be specified.")
            return pd.DataFrame()

        if rates is None:
            print(f"Error fetching data for {symbol} {_get_timeframe_name(timeframe)}: {mt5.last_error()}")
            return pd.DataFrame()

        if rates.shape[0] == 0:
            print(f"No data fetched for {symbol} {_get_timeframe_name(timeframe)}.")
            return pd.DataFrame()

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df.set_index('time', inplace=True)
        df.rename(columns={'tick_volume': 'volume'}, inplace=True) # Simplify volume name
        
        # Select and reorder columns for consistency
        df = df[['open', 'high', 'low', 'close', 'volume', 'spread', 'real_volume']]
        
        return df

    def get_multi_timeframe_data(self, symbol: str, primary_timeframe, higher_timeframes: list, num_candles: int) -> dict:
        """
        Fetches historical data for multiple timeframes for a given symbol using num_candles.

        Args:
            symbol (str): The trading symbol.
            primary_timeframe: The main MT5 timeframe for the model (e.g., M30).
            higher_timeframes (list): List of MT5 timeframe constants for trend context (e.g., [mt5.TIMEFRAME_H1, mt5.TIMEFRAME_H4]).
            num_candles (int): Number of candles to fetch for each timeframe.

        Returns:
            dict: A dictionary where keys are timeframe constants and values are pandas DataFrames.
                  Returns an empty dict if data fetching fails for the primary timeframe.
        """
        all_timeframe_data = {}

        # Fetch primary timeframe data first
        print(f"Fetching {_get_timeframe_name(primary_timeframe)} data for {symbol} (last {num_candles} candles)...")
        primary_df = self.fetch_data(symbol, primary_timeframe, num_candles=num_candles)
        if primary_df.empty:
            print(f"Failed to fetch primary timeframe data for {symbol}.")
            return {}
        all_timeframe_data[primary_timeframe] = primary_df

        # Fetch higher timeframes
        for tf in higher_timeframes:
            print(f"Fetching {_get_timeframe_name(tf)} data for {symbol} (last {num_candles} candles)...")
            df = self.fetch_data(symbol, tf, num_candles=num_candles)
            if df.empty:
                print(f"Warning: No data fetched for {symbol} {_get_timeframe_name(tf)}.")
            all_timeframe_data[tf] = df
        
        return all_timeframe_data