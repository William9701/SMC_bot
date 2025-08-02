# services/timeframe_service.py

import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Union
from enum import Enum
import logging
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TimeframeType(Enum):
    """Enumeration for timeframe types in SMC analysis"""
    SCALPING = "scalping"      # M1, M5
    ENTRY = "entry"            # M15, M30
    STRUCTURE = "structure"    # H1, H4
    TREND = "trend"            # D1, W1
    
@dataclass
class TimeframeInfo:
    """Information about a specific timeframe"""
    mt5_constant: int
    name: str
    minutes: int
    type: TimeframeType
    higher_timeframe: Optional[int] = None
    lower_timeframe: Optional[int] = None

class SMCTimeframeService:
    """
    Manages timeframe relationships and multi-timeframe analysis for SMC.
    Handles HTF/LTF coordination and timeframe hierarchy.
    """
    
    def __init__(self):
        # Define timeframe hierarchy with SMC-specific classifications
        self.timeframes = {
            mt5.TIMEFRAME_M1: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_M1,
                name="M1",
                minutes=1,
                type=TimeframeType.SCALPING,
                higher_timeframe=mt5.TIMEFRAME_M5
            ),
            mt5.TIMEFRAME_M5: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_M5,
                name="M5",
                minutes=5,
                type=TimeframeType.SCALPING,
                higher_timeframe=mt5.TIMEFRAME_M15,
                lower_timeframe=mt5.TIMEFRAME_M1
            ),
            mt5.TIMEFRAME_M15: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_M15,
                name="M15",
                minutes=15,
                type=TimeframeType.ENTRY,
                higher_timeframe=mt5.TIMEFRAME_M30,
                lower_timeframe=mt5.TIMEFRAME_M5
            ),
            mt5.TIMEFRAME_M30: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_M30,
                name="M30",
                minutes=30,
                type=TimeframeType.ENTRY,
                higher_timeframe=mt5.TIMEFRAME_H1,
                lower_timeframe=mt5.TIMEFRAME_M15
            ),
            mt5.TIMEFRAME_H1: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_H1,
                name="H1",
                minutes=60,
                type=TimeframeType.STRUCTURE,
                higher_timeframe=mt5.TIMEFRAME_H4,
                lower_timeframe=mt5.TIMEFRAME_M30
            ),
            mt5.TIMEFRAME_H4: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_H4,
                name="H4",
                minutes=240,
                type=TimeframeType.STRUCTURE,
                higher_timeframe=mt5.TIMEFRAME_D1,
                lower_timeframe=mt5.TIMEFRAME_H1
            ),
            mt5.TIMEFRAME_D1: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_D1,
                name="D1",
                minutes=1440,
                type=TimeframeType.TREND,
                higher_timeframe=mt5.TIMEFRAME_W1,
                lower_timeframe=mt5.TIMEFRAME_H4
            ),
            mt5.TIMEFRAME_W1: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_W1,
                name="W1",
                minutes=10080,
                type=TimeframeType.TREND,
                higher_timeframe=mt5.TIMEFRAME_MN1,
                lower_timeframe=mt5.TIMEFRAME_D1
            ),
            mt5.TIMEFRAME_MN1: TimeframeInfo(
                mt5_constant=mt5.TIMEFRAME_MN1,
                name="MN1",
                minutes=43200,  # Approximate
                type=TimeframeType.TREND,
                lower_timeframe=mt5.TIMEFRAME_W1
            )
        }
        
        # Define optimal timeframe combinations for SMC analysis
        self.smc_combinations = {
            # Entry timeframe: [Structure timeframes, Trend timeframes]
            mt5.TIMEFRAME_M15: {
                'structure': [mt5.TIMEFRAME_H1, mt5.TIMEFRAME_H4],
                'trend': [mt5.TIMEFRAME_D1],
                'entry_lower': [mt5.TIMEFRAME_M5]
            },
            mt5.TIMEFRAME_M30: {
                'structure': [mt5.TIMEFRAME_H1, mt5.TIMEFRAME_H4],
                'trend': [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                'entry_lower': [mt5.TIMEFRAME_M15]
            },
            mt5.TIMEFRAME_H1: {
                'structure': [mt5.TIMEFRAME_H4],
                'trend': [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                'entry_lower': [mt5.TIMEFRAME_M30, mt5.TIMEFRAME_M15]
            },
            mt5.TIMEFRAME_H4: {
                'structure': [],
                'trend': [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                'entry_lower': [mt5.TIMEFRAME_H1, mt5.TIMEFRAME_M30]
            }
        }
    
    def get_timeframe_info(self, timeframe: int) -> Optional[TimeframeInfo]:
        """Get information about a specific timeframe"""
        return self.timeframes.get(timeframe)
    
    def get_higher_timeframe(self, current_timeframe: int, steps: int = 1) -> Optional[int]:
        """
        Get higher timeframe(s) for HTF analysis
        
        Args:
            current_timeframe: Current MT5 timeframe constant
            steps: Number of steps higher (default 1)
        
        Returns:
            Higher timeframe constant or None if not available
        """
        tf_info = self.timeframes.get(current_timeframe)
        if not tf_info:
            return None
        
        higher_tf = tf_info.higher_timeframe
        
        # If we need to go multiple steps higher
        for _ in range(steps - 1):
            if higher_tf is None:
                break
            higher_tf_info = self.timeframes.get(higher_tf)
            if higher_tf_info:
                higher_tf = higher_tf_info.higher_timeframe
            else:
                break
        
        return higher_tf
    
    def get_lower_timeframe(self, current_timeframe: int, steps: int = 1) -> Optional[int]:
        """
        Get lower timeframe(s) for LTF analysis
        
        Args:
            current_timeframe: Current MT5 timeframe constant  
            steps: Number of steps lower (default 1)
        
        Returns:
            Lower timeframe constant or None if not available
        """
        tf_info = self.timeframes.get(current_timeframe)
        if not tf_info:
            return None
        
        lower_tf = tf_info.lower_timeframe
        
        # If we need to go multiple steps lower
        for _ in range(steps - 1):
            if lower_tf is None:
                break
            lower_tf_info = self.timeframes.get(lower_tf)
            if lower_tf_info:
                lower_tf = lower_tf_info.lower_timeframe
            else:
                break
        
        return lower_tf
    
    def get_smc_timeframe_set(self, primary_timeframe: int) -> Dict[str, List[int]]:
        """
        Get optimal timeframe combination for SMC analysis
        
        Args:
            primary_timeframe: Primary analysis timeframe
        
        Returns:
            Dictionary with structure, trend, and entry_lower timeframes
        """
        return self.smc_combinations.get(primary_timeframe, {
            'structure': [],
            'trend': [],
            'entry_lower': []
        })
    
    def validate_timeframe_relationship(self, htf: int, ltf: int) -> bool:
        """
        Validate that two timeframes have a valid HTF/LTF relationship
        
        Args:
            htf: Higher timeframe constant
            ltf: Lower timeframe constant
        
        Returns:
            True if valid relationship, False otherwise
        """
        htf_info = self.timeframes.get(htf)
        ltf_info = self.timeframes.get(ltf)
        
        if not htf_info or not ltf_info:
            return False
        
        # HTF should have more minutes than LTF
        return htf_info.minutes > ltf_info.minutes
    
    def calculate_timeframe_ratio(self, htf: int, ltf: int) -> Optional[int]:
        """
        Calculate the ratio between two timeframes
        
        Args:
            htf: Higher timeframe constant
            ltf: Lower timeframe constant
        
        Returns:
            Ratio (how many LTF candles fit in one HTF candle) or None
        """
        if not self.validate_timeframe_relationship(htf, ltf):
            return None
        
        htf_info = self.timeframes.get(htf)
        ltf_info = self.timeframes.get(ltf)
        
        return htf_info.minutes // ltf_info.minutes
    
    def align_timeframes(self, htf_data: pd.DataFrame, ltf_data: pd.DataFrame,
                        htf_timeframe: int, ltf_timeframe: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Align two timeframe datasets for multi-timeframe analysis
        
        Args:
            htf_data: Higher timeframe DataFrame
            ltf_data: Lower timeframe DataFrame
            htf_timeframe: HTF constant
            ltf_timeframe: LTF constant
        
        Returns:
            Tuple of aligned (htf_data, ltf_data)
        """
        try:
            if htf_data.empty or ltf_data.empty:
                logger.warning("One or both DataFrames are empty")
                return htf_data, ltf_data
            
            # Get timeframe information
            htf_info = self.timeframes.get(htf_timeframe)
            ltf_info = self.timeframes.get(ltf_timeframe)
            
            if not htf_info or not ltf_info:
                logger.error("Invalid timeframe constants")
                return htf_data, ltf_data
            
            # Find overlapping time range
            htf_start = htf_data.index.min()
            htf_end = htf_data.index.max()
            ltf_start = ltf_data.index.min()
            ltf_end = ltf_data.index.max()
            
            # Use the overlapping period
            start_time = max(htf_start, ltf_start)
            end_time = min(htf_end, ltf_end)
            
            # Filter both datasets to overlapping period
            aligned_htf = htf_data.loc[start_time:end_time].copy()
            aligned_ltf = ltf_data.loc[start_time:end_time].copy()
            
            logger.info(f"Aligned timeframes: HTF {len(aligned_htf)} candles, "
                       f"LTF {len(aligned_ltf)} candles")
            
            return aligned_htf, aligned_ltf
            
        except Exception as e:
            logger.error(f"Error aligning timeframes: {e}")
            return htf_data, ltf_data
    
    def get_ltf_candles_in_htf_period(self, htf_candle_time: datetime, 
                                     ltf_data: pd.DataFrame, 
                                     htf_timeframe: int,
                                     ltf_timeframe: int) -> pd.DataFrame:
        """
        Get all LTF candles that occurred during a specific HTF candle period
        
        Args:
            htf_candle_time: Timestamp of the HTF candle
            ltf_data: LTF DataFrame
            htf_timeframe: HTF constant
            ltf_timeframe: LTF constant
            
        Returns:
            DataFrame containing LTF candles within the HTF period
        """
        try:
            htf_info = self.timeframes.get(htf_timeframe)
            if not htf_info:
                return pd.DataFrame()
            
            # Calculate HTF candle period
            period_start = htf_candle_time
            period_end = htf_candle_time + timedelta(minutes=htf_info.minutes)
            
            # Filter LTF data for this period
            ltf_period = ltf_data.loc[period_start:period_end]
            
            # Remove the last candle if it's exactly at period_end (belongs to next HTF candle)
            if not ltf_period.empty and ltf_period.index[-1] == period_end:
                ltf_period = ltf_period.iloc[:-1]
            
            return ltf_period
            
        except Exception as e:
            logger.error(f"Error getting LTF candles in HTF period: {e}")
            return pd.DataFrame()
    
    def detect_timeframe_alignment(self, htf_data: pd.DataFrame, ltf_data: pd.DataFrame,
                                  htf_timeframe: int, ltf_timeframe: int) -> Dict:
        """
        Detect alignment quality between timeframes
        
        Returns:
            Dictionary with alignment metrics
        """
        try:
            alignment_info = {
                'is_valid_relationship': self.validate_timeframe_relationship(htf_timeframe, ltf_timeframe),
                'ratio': self.calculate_timeframe_ratio(htf_timeframe, ltf_timeframe),
                'htf_candles': len(htf_data),
                'ltf_candles': len(ltf_data),
                'expected_ltf_candles': 0,
                'alignment_quality': 0.0,
                'time_overlap': 0.0
            }
            
            if not alignment_info['is_valid_relationship']:
                return alignment_info
            
            ratio = alignment_info['ratio']
            alignment_info['expected_ltf_candles'] = len(htf_data) * ratio
            
            # Calculate alignment quality (how close actual vs expected LTF candles)
            if alignment_info['expected_ltf_candles'] > 0:
                alignment_info['alignment_quality'] = min(1.0, 
                    len(ltf_data) / alignment_info['expected_ltf_candles'])
            
            # Calculate time overlap percentage
            if not htf_data.empty and not ltf_data.empty:
                htf_span = (htf_data.index.max() - htf_data.index.min()).total_seconds()
                ltf_span = (ltf_data.index.max() - ltf_data.index.min()).total_seconds()
                
                if htf_span > 0:
                    alignment_info['time_overlap'] = min(1.0, ltf_span / htf_span)
            
            return alignment_info
            
        except Exception as e:
            logger.error(f"Error detecting timeframe alignment: {e}")
            return {'error': str(e)}
    
    def get_recommended_candle_count(self, timeframe: int, analysis_type: str = "structure") -> int:
        """
        Get recommended number of candles for different types of SMC analysis
        
        Args:
            timeframe: MT5 timeframe constant
            analysis_type: Type of analysis ("structure", "entry", "backtest")
        
        Returns:
            Recommended number of candles
        """
        tf_info = self.timeframes.get(timeframe)
        if not tf_info:
            return 500  # Default fallback
        
        # Recommendations based on timeframe type and analysis purpose
        base_recommendations = {
            TimeframeType.SCALPING: {
                "structure": 200,
                "entry": 100,
                "backtest": 2000
            },
            TimeframeType.ENTRY: {
                "structure": 500,
                "entry": 200,
                "backtest": 1500
            },
            TimeframeType.STRUCTURE: {
                "structure": 1000,
                "entry": 300,
                "backtest": 1000
            },
            TimeframeType.TREND: {
                "structure": 2000,
                "entry": 500,
                "backtest": 500
            }
        }
        
        return base_recommendations.get(tf_info.type, {}).get(analysis_type, 500)
    
    def get_timeframe_name(self, timeframe: int) -> str:
        """Get readable name for timeframe"""
        tf_info = self.timeframes.get(timeframe)
        return tf_info.name if tf_info else f"UNKNOWN_{timeframe}"
    
    def get_all_timeframes(self) -> Dict[int, TimeframeInfo]:
        """Get all available timeframes"""
        return self.timeframes.copy()
    
    def get_timeframes_by_type(self, tf_type: TimeframeType) -> List[int]:
        """Get all timeframes of a specific type"""
        return [tf_const for tf_const, info in self.timeframes.items() 
                if info.type == tf_type]