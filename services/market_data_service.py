# services/market_data_service.py

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import MetaTrader5 as mt5
from typing import Dict, List, Optional, Tuple
import logging
from dataclasses import dataclass

# Import your existing data fetcher
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from data.data_fetcher import MT5DataFetcher

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class SMCDataPoint:
    """Enhanced data point with SMC-specific metadata"""
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    spread: float
    real_volume: int
    timeframe: str
    symbol: str
    # SMC-specific fields
    is_valid: bool = True
    gap_detected: bool = False
    high_volume: bool = False
    body_size: float = 0.0
    wick_ratio: float = 0.0

class SMCMarketDataService:
    """
    Enhanced market data service for SMC analysis.
    Wraps MT5DataFetcher with SMC-specific functionality.
    """
    
    def __init__(self):
        self.mt5_fetcher = MT5DataFetcher()
        self.initialized = False
        self.data_cache = {}  # Cache for frequently accessed data
        
        # SMC-specific thresholds (will be configurable later)
        self.volume_threshold_multiplier = 1.5  # For detecting high volume candles
        self.gap_threshold_pips = 5  # Minimum gap size in pips
        self.min_body_size_pips = 2  # Minimum candle body size for analysis
        
    def initialize(self) -> bool:
        """Initialize the service and MT5 connection"""
        try:
            success = self.mt5_fetcher.initialize_mt5()
            if success:
                self.initialized = True
                logger.info("SMC Market Data Service initialized successfully")
            else:
                logger.error("Failed to initialize SMC Market Data Service")
            return success
        except Exception as e:
            logger.error(f"Error initializing SMC Market Data Service: {e}")
            return False
    
    def shutdown(self):
        """Shutdown the service and MT5 connection"""
        try:
            self.mt5_fetcher.shutdown_mt5()
            self.initialized = False
            self.data_cache.clear()
            logger.info("SMC Market Data Service shutdown complete")
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    def get_ohlcv_data(self, symbol: str, timeframe, num_candles: int, 
                       enhance_for_smc: bool = True) -> pd.DataFrame:
        """
        Get OHLCV data with optional SMC enhancements
        
        Args:
            symbol: Trading symbol (e.g., "EURUSD")
            timeframe: MT5 timeframe constant
            num_candles: Number of candles to fetch
            enhance_for_smc: Whether to add SMC-specific analysis
        
        Returns:
            Enhanced DataFrame with SMC metadata
        """
        if not self.initialized:
            logger.error("Service not initialized. Call initialize() first.")
            return pd.DataFrame()
        
        try:
            # Get data using your existing fetcher
            df = self.mt5_fetcher.get_symbol_data(symbol, timeframe, num_candles)
            
            if df.empty:
                logger.warning(f"No data retrieved for {symbol}")
                return df
            
            if enhance_for_smc:
                df = self._enhance_data_for_smc(df, symbol, timeframe)
            
            # Cache the data for potential reuse
            cache_key = f"{symbol}_{timeframe}_{num_candles}"
            self.data_cache[cache_key] = df.copy()
            
            logger.info(f"Retrieved and enhanced {len(df)} candles for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Error getting OHLCV data for {symbol}: {e}")
            return pd.DataFrame()
    
    def get_real_time_data(self, symbol: str) -> Optional[Dict]:
        """
        Get current real-time tick data for a symbol
        
        Returns:
            Dictionary with current price data or None if failed
        """
        if not self.initialized:
            return None
        
        try:
            # Get current tick
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                return None
            
            return {
                'symbol': symbol,
                'bid': tick.bid,
                'ask': tick.ask,
                'last': tick.last,
                'volume': tick.volume,
                'time': datetime.fromtimestamp(tick.time),
                'spread': tick.ask - tick.bid
            }
        except Exception as e:
            logger.error(f"Error getting real-time data for {symbol}: {e}")
            return None
    
    def validate_data_integrity(self, df: pd.DataFrame, symbol: str) -> Tuple[bool, List[str]]:
        """
        Validate data integrity for SMC analysis
        
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        if df.empty:
            issues.append("DataFrame is empty")
            return False, issues
        
        # Check for required columns
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            issues.append(f"Missing columns: {missing_columns}")
        
        # Check for NaN values
        if df[required_columns].isnull().any().any():
            issues.append("NaN values found in OHLC data")
        
        # Check price consistency
        invalid_ohlc = (df['high'] < df['low']) | (df['high'] < df['open']) | \
                      (df['high'] < df['close']) | (df['low'] > df['open']) | \
                      (df['low'] > df['close'])
        
        if invalid_ohlc.any():
            issues.append(f"Invalid OHLC relationships found in {invalid_ohlc.sum()} candles")
        
        # Check for zero or negative prices
        if (df[['open', 'high', 'low', 'close']] <= 0).any().any():
            issues.append("Zero or negative prices found")
        
        # Check for unrealistic price gaps (more than 10% change)
        if len(df) > 1:
            price_changes = df['close'].pct_change().abs()
            extreme_changes = price_changes > 0.10
            if extreme_changes.any():
                issues.append(f"Extreme price changes detected: {extreme_changes.sum()} occurrences")
        
        # Check data continuity (no major time gaps)
        if len(df) > 1:
            time_diffs = df.index.to_series().diff()
            # This will need timeframe-specific logic later
            
        is_valid = len(issues) == 0
        
        if not is_valid:
            logger.warning(f"Data validation issues for {symbol}: {issues}")
        
        return is_valid, issues
    
    def resample_timeframe(self, df: pd.DataFrame, target_timeframe: str) -> pd.DataFrame:
        """
        Resample data to different timeframe
        
        Args:
            df: Source DataFrame
            target_timeframe: Target timeframe ('5min', '15min', '1H', '4H', '1D')
        
        Returns:
            Resampled DataFrame
        """
        if df.empty:
            return df
        
        try:
            # Mapping of timeframe strings to pandas resample codes
            timeframe_map = {
                '1min': '1T',
                '5min': '5T',
                '15min': '15T',
                '30min': '30T',
                '1H': '1H',
                '4H': '4H',
                '1D': '1D',
                '1W': '1W'
            }
            
            if target_timeframe not in timeframe_map:
                logger.error(f"Unsupported timeframe: {target_timeframe}")
                return pd.DataFrame()
            
            resample_rule = timeframe_map[target_timeframe]
            
            # Resample OHLCV data
            resampled = df.resample(resample_rule).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum',
                'spread': 'mean',
                'real_volume': 'sum'
            }).dropna()
            
            logger.info(f"Resampled {len(df)} candles to {len(resampled)} {target_timeframe} candles")
            return resampled
            
        except Exception as e:
            logger.error(f"Error resampling to {target_timeframe}: {e}")
            return pd.DataFrame()
    
    def _enhance_data_for_smc(self, df: pd.DataFrame, symbol: str, timeframe) -> pd.DataFrame:
        """
        Add SMC-specific enhancements to the data
        
        Args:
            df: Raw OHLCV DataFrame
            symbol: Trading symbol
            timeframe: MT5 timeframe constant
        
        Returns:
            Enhanced DataFrame with SMC metadata
        """
        try:
            # Create a copy to avoid modifying original
            enhanced_df = df.copy()
            
            # Add basic SMC calculations
            enhanced_df['body_size'] = abs(enhanced_df['close'] - enhanced_df['open'])
            enhanced_df['upper_wick'] = enhanced_df['high'] - enhanced_df[['open', 'close']].max(axis=1)
            enhanced_df['lower_wick'] = enhanced_df[['open', 'close']].min(axis=1) - enhanced_df['low']
            enhanced_df['total_range'] = enhanced_df['high'] - enhanced_df['low']
            
            # Calculate wick ratios
            enhanced_df['upper_wick_ratio'] = enhanced_df['upper_wick'] / enhanced_df['total_range']
            enhanced_df['lower_wick_ratio'] = enhanced_df['lower_wick'] / enhanced_df['total_range']
            enhanced_df['body_ratio'] = enhanced_df['body_size'] / enhanced_df['total_range']
            
            # Identify candle types
            enhanced_df['is_bullish'] = enhanced_df['close'] > enhanced_df['open']
            enhanced_df['is_bearish'] = enhanced_df['close'] < enhanced_df['open']
            enhanced_df['is_doji'] = enhanced_df['body_size'] < (enhanced_df['total_range'] * 0.1)
            
            # Identify high volume candles
            volume_ma = enhanced_df['volume'].rolling(window=20).mean()
            enhanced_df['is_high_volume'] = enhanced_df['volume'] > (volume_ma * self.volume_threshold_multiplier)
            
            # Identify potential gaps (will be enhanced in later phases)
            if len(enhanced_df) > 1:
                enhanced_df['gap_up'] = enhanced_df['low'] > enhanced_df['high'].shift(1)
                enhanced_df['gap_down'] = enhanced_df['high'] < enhanced_df['low'].shift(1)
                enhanced_df['has_gap'] = enhanced_df['gap_up'] | enhanced_df['gap_down']
            else:
                enhanced_df['gap_up'] = False
                enhanced_df['gap_down'] = False
                enhanced_df['has_gap'] = False
            
            # Add timeframe and symbol metadata
            enhanced_df['symbol'] = symbol
            enhanced_df['timeframe'] = self._get_timeframe_name(timeframe)
            
            # Mark data validity (basic check)
            enhanced_df['is_valid_smc'] = (
                (enhanced_df['body_size'] > 0) &  # Has some body
                (enhanced_df['total_range'] > 0) &  # Has some range
                (~enhanced_df.isnull().any(axis=1))  # No NaN values
            )
            
            logger.info(f"Enhanced {len(enhanced_df)} candles with SMC metadata")
            return enhanced_df
            
        except Exception as e:
            logger.error(f"Error enhancing data for SMC: {e}")
            return df  # Return original data if enhancement fails
    
    def _get_timeframe_name(self, timeframe_code) -> str:
        """Convert MT5 timeframe code to readable name"""
        timeframe_map = {
            mt5.TIMEFRAME_M1: "M1",
            mt5.TIMEFRAME_M5: "M5",
            mt5.TIMEFRAME_M15: "M15",
            mt5.TIMEFRAME_M30: "M30",
            mt5.TIMEFRAME_H1: "H1",
            mt5.TIMEFRAME_H4: "H4",
            mt5.TIMEFRAME_D1: "D1",
            mt5.TIMEFRAME_W1: "W1",
            mt5.TIMEFRAME_MN1: "MN1"
        }
        return timeframe_map.get(timeframe_code, f"UNKNOWN_{timeframe_code}")
    
    def get_cached_data(self, symbol: str, timeframe, num_candles: int) -> Optional[pd.DataFrame]:
        """Get cached data if available"""
        cache_key = f"{symbol}_{timeframe}_{num_candles}"
        return self.data_cache.get(cache_key)
    
    def clear_cache(self):
        """Clear the data cache"""
        self.data_cache.clear()
        logger.info("Data cache cleared")
    
    def get_cache_info(self) -> Dict:
        """Get information about cached data"""
        return {
            'cache_size': len(self.data_cache),
            'cached_keys': list(self.data_cache.keys())
        }