# config/smc_config.py

import MetaTrader5 as mt5
from datetime import timedelta
from typing import Dict, List, Any
from dataclasses import dataclass
import os

@dataclass
class TimeframeConfig:
    """Configuration for specific timeframe analysis"""
    name: str
    mt5_constant: int
    analysis_candles: int
    structure_candles: int
    backtest_candles: int
    min_swing_bars: int

@dataclass
class AnalysisConfig:
    """Configuration for analysis parameters"""
    # Market Structure
    min_trend_strength: float
    swing_detection_bars: int
    structure_break_confirmation_bars: int
    
    # Supply/Demand Zones
    min_zone_strength: float
    max_zone_age_hours: int
    zone_test_lookback: int
    
    # Fair Value Gaps
    min_gap_size_pips: float
    max_gap_age_hours: int
    fvg_fill_threshold: float
    
    # Risk Management
    max_risk_per_trade: float
    max_portfolio_risk: float
    min_risk_reward_ratio: float

class SMCConfig:
    """
    Central configuration for SMC Trading Bot
    Contains all configurable parameters organized by functionality
    """
    
    def __init__(self, environment: str = "development"):
        self.environment = environment
        self._load_base_config()
        self._load_environment_config()
    
    def _load_base_config(self):
        """Load base configuration common to all environments"""
        
        # ==== TIMEFRAME CONFIGURATIONS ====
        self.timeframes = {
            mt5.TIMEFRAME_M1: TimeframeConfig(
                name="M1",
                mt5_constant=mt5.TIMEFRAME_M1,
                analysis_candles=200,
                structure_candles=500,
                backtest_candles=2000,
                min_swing_bars=3
            ),
            mt5.TIMEFRAME_M5: TimeframeConfig(
                name="M5",
                mt5_constant=mt5.TIMEFRAME_M5,
                analysis_candles=300,
                structure_candles=800,
                backtest_candles=1500,
                min_swing_bars=3
            ),
            mt5.TIMEFRAME_M15: TimeframeConfig(
                name="M15",
                mt5_constant=mt5.TIMEFRAME_M15,
                analysis_candles=500,
                structure_candles=1000,
                backtest_candles=1200,
                min_swing_bars=5
            ),
            mt5.TIMEFRAME_M30: TimeframeConfig(
                name="M30",
                mt5_constant=mt5.TIMEFRAME_M30,
                analysis_candles=400,
                structure_candles=800,
                backtest_candles=1000,
                min_swing_bars=5
            ),
            mt5.TIMEFRAME_H1: TimeframeConfig(
                name="H1",
                mt5_constant=mt5.TIMEFRAME_H1,
                analysis_candles=500,
                structure_candles=1000,
                backtest_candles=800,
                min_swing_bars=7
            ),
            mt5.TIMEFRAME_H4: TimeframeConfig(
                name="H4",
                mt5_constant=mt5.TIMEFRAME_H4,
                analysis_candles=300,
                structure_candles=600,
                backtest_candles=600,
                min_swing_bars=7
            ),
            mt5.TIMEFRAME_D1: TimeframeConfig(
                name="D1",
                mt5_constant=mt5.TIMEFRAME_D1,
                analysis_candles=500,
                structure_candles=1000,
                backtest_candles=500,
                min_swing_bars=10
            ),
            mt5.TIMEFRAME_W1: TimeframeConfig(
                name="W1",
                mt5_constant=mt5.TIMEFRAME_W1,
                analysis_candles=200,
                structure_candles=400,
                backtest_candles=300,
                min_swing_bars=5
            )
        }
        
        # ==== SYMBOL CONFIGURATIONS ====
        self.symbols = {
            # Major Forex Pairs
            "EURUSD": {
                "pip_value": 0.0001,
                "min_stop_distance": 10,
                "typical_spread": 1.5,
                "active_hours": [(8, 17), (13, 22)],  # London, NY sessions
                "session_timezone": "UTC"
            },
            "GBPUSD": {
                "pip_value": 0.0001,
                "min_stop_distance": 15,
                "typical_spread": 2.0,
                "active_hours": [(8, 17), (13, 22)],
                "session_timezone": "UTC"
            },
            "USDJPY": {
                "pip_value": 0.01,
                "min_stop_distance": 12,
                "typical_spread": 1.5,
                "active_hours": [(0, 9), (13, 22)],  # Tokyo, NY sessions
                "session_timezone": "UTC"
            },
            "USDCHF": {
                "pip_value": 0.0001,
                "min_stop_distance": 12,
                "typical_spread": 2.5,
                "active_hours": [(8, 17), (13, 22)],
                "session_timezone": "UTC"
            },
            "AUDUSD": {
                "pip_value": 0.0001,
                "min_stop_distance": 15,
                "typical_spread": 2.0,
                "active_hours": [(22, 7), (13, 22)],  # Sydney, NY sessions
                "session_timezone": "UTC"
            },
            "USDCAD": {
                "pip_value": 0.0001,
                "min_stop_distance": 12,
                "typical_spread": 2.5,
                "active_hours": [(13, 22)],  # NY session
                "session_timezone": "UTC"
            },
            "NZDUSD": {
                "pip_value": 0.0001,
                "min_stop_distance": 18,
                "typical_spread": 3.0,
                "active_hours": [(22, 7), (13, 22)],
                "session_timezone": "UTC"
            }
        }
        
        # ==== ANALYSIS PARAMETERS ====
        self.analysis = AnalysisConfig(
            # Market Structure
            min_trend_strength=0.6,
            swing_detection_bars=5,
            structure_break_confirmation_bars=2,
            
            # Supply/Demand Zones
            min_zone_strength=0.7,
            max_zone_age_hours=168,  # 1 week
            zone_test_lookback=50,
            
            # Fair Value Gaps
            min_gap_size_pips=3.0,
            max_gap_age_hours=72,  # 3 days
            fvg_fill_threshold=0.8,  # 80% fill considered filled
            
            # Risk Management
            max_risk_per_trade=0.02,  # 2% per trade
            max_portfolio_risk=0.10,  # 10% total portfolio risk
            min_risk_reward_ratio=1.5
        )
        
        # ==== DATA QUALITY PARAMETERS ====
        self.data_quality = {
            "max_price_change_pct": 0.15,  # 15% max change per candle
            "min_data_quality_score": 0.8,  # Minimum quality score to proceed
            "max_spread_pct": 0.05,  # 5% max spread
            "volume_threshold_multiplier": 1.5,  # For high volume detection
            "min_candles_for_analysis": 50,
            "max_gap_hours": 72
        }
        
        # ==== SMC STRATEGY PARAMETERS ====
        self.strategy = {
            # Market Structure
            "trend_confirmation_bars": 3,
            "higher_high_threshold": 0.0001,  # Minimum difference for HH/LL
            "structure_invalidation_bars": 10,
            
            # Break of Structure
            "bos_confirmation_bars": 2,
            "bos_volume_multiplier": 1.3,  # Volume should be 30% above average
            "internal_bos_ratio": 0.6,  # Internal BOS strength relative to external
            
            # Change of Character
            "choch_confirmation_bars": 3,
            "liquidity_sweep_threshold": 0.5,  # Max pips beyond level for sweep
            "choch_volume_confirmation": True,
            
            # Supply/Demand Zones
            "zone_base_min_bars": 2,  # Minimum bars in consolidation
            "zone_base_max_bars": 20,  # Maximum bars in consolidation
            "aggressive_move_threshold": 2.0,  # Minimum pips for aggressive move
            "zone_respect_confirmation": 0.7,  # Price must react 70% of zone height
            "max_zones_per_direction": 3,  # Max active zones per direction
            
            # Fair Value Gaps
            "fvg_min_gap_multiplier": 1.5,  # Gap must be 1.5x average candle body
            "fvg_max_candles_to_fill": 20,  # Max candles to wait for fill
            "fvg_partial_fill_threshold": 0.618,  # 61.8% fill threshold
            
            # Breaker Blocks
            "breaker_min_test_count": 1,  # Min tests before zone becomes breaker
            "breaker_strength_multiplier": 1.2,  # Breaker zones are 20% stronger
            "breaker_max_age_hours": 120,  # 5 days max age
        }
        
        # ==== MULTI-TIMEFRAME SETTINGS ====
        self.multi_timeframe = {
            # Primary analysis combinations
            "combinations": {
                mt5.TIMEFRAME_M15: {
                    "structure_tf": [mt5.TIMEFRAME_H1, mt5.TIMEFRAME_H4],
                    "trend_tf": [mt5.TIMEFRAME_D1],
                    "entry_tf": [mt5.TIMEFRAME_M5],
                    "confluence_weight": 0.8
                },
                mt5.TIMEFRAME_M30: {
                    "structure_tf": [mt5.TIMEFRAME_H4],
                    "trend_tf": [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                    "entry_tf": [mt5.TIMEFRAME_M15],
                    "confluence_weight": 0.85
                },
                mt5.TIMEFRAME_H1: {
                    "structure_tf": [mt5.TIMEFRAME_H4],
                    "trend_tf": [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                    "entry_tf": [mt5.TIMEFRAME_M30],
                    "confluence_weight": 0.9
                },
                mt5.TIMEFRAME_H4: {
                    "structure_tf": [],
                    "trend_tf": [mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1],
                    "entry_tf": [mt5.TIMEFRAME_H1],
                    "confluence_weight": 0.95
                }
            },
            
            # Alignment requirements
            "min_timeframe_alignment": 0.7,  # 70% alignment required
            "trend_alignment_weight": 0.4,
            "structure_alignment_weight": 0.6
        }
        
        # ==== SIGNAL GENERATION ====
        self.signals = {
            # Signal quality thresholds
            "min_signal_confidence": 0.6,
            "high_quality_threshold": 0.8,
            "max_signals_per_symbol": 2,
            
            # Confluence requirements
            "min_confluence_factors": 2,  # Minimum confirmations needed
            "confluence_weights": {
                "trend_alignment": 0.25,
                "structure_confirmation": 0.30,
                "zone_quality": 0.20,
                "volume_confirmation": 0.15,
                "multi_tf_alignment": 0.10
            },
            
            # Signal filtering
            "filter_overlapping_signals": True,
            "min_signal_distance_pips": 20,
            "signal_cooldown_bars": 5
        }
        
        # ==== LOGGING AND MONITORING ====
        self.logging = {
            "level": "INFO",
            "file_rotation": True,
            "max_file_size_mb": 10,
            "backup_count": 5,
            "console_output": True,
            "detailed_analysis_logging": False
        }
    
    def _load_environment_config(self):
        """Load environment-specific configurations"""
        
        if self.environment == "development":
            self._load_development_config()
        elif self.environment == "testing":
            self._load_testing_config()
        elif self.environment == "production":
            self._load_production_config()
        else:
            raise ValueError(f"Unknown environment: {self.environment}")
    
    def _load_development_config(self):
        """Development environment configuration"""
        
        # More conservative settings for development
        self.analysis.max_risk_per_trade = 0.01  # 1% risk in dev
        self.analysis.min_risk_reward_ratio = 2.0  # Higher R:R in dev
        
        # More detailed logging
        self.logging["level"] = "DEBUG"
        self.logging["detailed_analysis_logging"] = True
        self.logging["console_output"] = True
        
        # Lower quality thresholds for testing
        self.data_quality["min_data_quality_score"] = 0.7
        self.signals["min_signal_confidence"] = 0.5
        
        # Allow more signals for testing
        self.signals["max_signals_per_symbol"] = 5
        
        # Shorter timeouts for faster iteration
        self.strategy["zone_base_max_bars"] = 15
        self.strategy["fvg_max_candles_to_fill"] = 15
    
    def _load_testing_config(self):
        """Testing environment configuration"""
        
        # Optimized for backtesting
        self.analysis.max_risk_per_trade = 0.02
        
        # Disable real-time features
        self.logging["console_output"] = False
        self.logging["level"] = "WARNING"
        
        # Faster execution settings
        self.signals["signal_cooldown_bars"] = 3
        self.data_quality["min_candles_for_analysis"] = 30
        
        # Allow more aggressive testing
        self.signals["min_signal_confidence"] = 0.4
        self.data_quality["min_data_quality_score"] = 0.6
    
    def _load_production_config(self):
        """Production environment configuration"""
        
        # Conservative settings for live trading
        self.analysis.max_risk_per_trade = 0.015  # 1.5% max risk
        self.analysis.min_risk_reward_ratio = 2.0
        
        # High quality requirements
        self.data_quality["min_data_quality_score"] = 0.85
        self.signals["min_signal_confidence"] = 0.75
        self.signals["high_quality_threshold"] = 0.85
        
        # Conservative signal generation
        self.signals["max_signals_per_symbol"] = 1
        self.signals["min_confluence_factors"] = 3
        
        # Minimal logging for performance
        self.logging["level"] = "INFO"
        self.logging["console_output"] = False
        self.logging["detailed_analysis_logging"] = False
    
    # ==== CONFIGURATION ACCESS METHODS ====
    
    def get_timeframe_config(self, timeframe: int) -> TimeframeConfig:
        """Get configuration for specific timeframe"""
        return self.timeframes.get(timeframe)
    
    def get_symbol_config(self, symbol: str) -> Dict[str, Any]:
        """Get configuration for specific symbol"""
        return self.symbols.get(symbol, {})
    
    def get_pip_value(self, symbol: str) -> float:
        """Get pip value for symbol"""
        symbol_config = self.get_symbol_config(symbol)
        return symbol_config.get("pip_value", 0.0001)
    
    def get_min_stop_distance(self, symbol: str) -> int:
        """Get minimum stop distance for symbol"""
        symbol_config = self.get_symbol_config(symbol)
        return symbol_config.get("min_stop_distance", 10)
    
    def is_symbol_active(self, symbol: str, current_hour: int) -> bool:
        """Check if symbol is in active trading hours"""
        symbol_config = self.get_symbol_config(symbol)
        active_hours = symbol_config.get("active_hours", [(0, 24)])
        
        for start_hour, end_hour in active_hours:
            if start_hour <= current_hour < end_hour:
                return True
            # Handle overnight sessions (e.g., 22-7)
            if start_hour > end_hour and (current_hour >= start_hour or current_hour < end_hour):
                return True
        
        return False
    
    def get_analysis_candles(self, timeframe: int) -> int:
        """Get number of candles needed for analysis"""
        tf_config = self.get_timeframe_config(timeframe)
        return tf_config.analysis_candles if tf_config else 500
    
    def get_structure_candles(self, timeframe: int) -> int:
        """Get number of candles needed for structure analysis"""
        tf_config = self.get_timeframe_config(timeframe)
        return tf_config.structure_candles if tf_config else 1000
    
    def get_backtest_candles(self, timeframe: int) -> int:
        """Get number of candles needed for backtesting"""
        tf_config = self.get_timeframe_config(timeframe)
        return tf_config.backtest_candles if tf_config else 1000
    
    def get_multi_tf_config(self, primary_tf: int) -> Dict[str, Any]:
        """Get multi-timeframe configuration for primary timeframe"""
        return self.multi_timeframe["combinations"].get(primary_tf, {})
    
    def validate_config(self) -> List[str]:
        """Validate configuration for consistency"""
        issues = []
        
        # Check risk management consistency
        if self.analysis.max_risk_per_trade >= self.analysis.max_portfolio_risk:
            issues.append("max_risk_per_trade should be less than max_portfolio_risk")
        
        # Check signal thresholds
        if self.signals["min_signal_confidence"] > self.signals["high_quality_threshold"]:
            issues.append("min_signal_confidence should be <= high_quality_threshold")
        
        # Check timeframe configurations
        for tf, config in self.timeframes.items():
            if config.analysis_candles > config.structure_candles:
                issues.append(f"analysis_candles > structure_candles for {config.name}")
        
        # Check data quality thresholds
        if self.data_quality["min_data_quality_score"] > 1.0:
            issues.append("min_data_quality_score should be <= 1.0")
        
        return issues
    
    def update_config(self, section: str, key: str, value: Any) -> bool:
        """Update configuration value dynamically"""
        try:
            if section == "analysis":
                setattr(self.analysis, key, value)
            elif hasattr(self, section):
                getattr(self, section)[key] = value
            else:
                return False
            return True
        except Exception:
            return False
    
    def export_config(self) -> Dict[str, Any]:
        """Export current configuration as dictionary"""
        return {
            "environment": self.environment,
            "timeframes": {tf: {
                "name": config.name,
                "analysis_candles": config.analysis_candles,
                "structure_candles": config.structure_candles,
                "backtest_candles": config.backtest_candles,
                "min_swing_bars": config.min_swing_bars
            } for tf, config in self.timeframes.items()},
            "symbols": self.symbols,
            "analysis": {
                "min_trend_strength": self.analysis.min_trend_strength,
                "swing_detection_bars": self.analysis.swing_detection_bars,
                "structure_break_confirmation_bars": self.analysis.structure_break_confirmation_bars,
                "min_zone_strength": self.analysis.min_zone_strength,
                "max_zone_age_hours": self.analysis.max_zone_age_hours,
                "zone_test_lookback": self.analysis.zone_test_lookback,
                "min_gap_size_pips": self.analysis.min_gap_size_pips,
                "max_gap_age_hours": self.analysis.max_gap_age_hours,
                "fvg_fill_threshold": self.analysis.fvg_fill_threshold,
                "max_risk_per_trade": self.analysis.max_risk_per_trade,
                "max_portfolio_risk": self.analysis.max_portfolio_risk,
                "min_risk_reward_ratio": self.analysis.min_risk_reward_ratio
            },
            "data_quality": self.data_quality,
            "strategy": self.strategy,
            "multi_timeframe": self.multi_timeframe,
            "signals": self.signals,
            "logging": self.logging
        }

# Create global config instance
smc_config = SMCConfig()

# Convenience functions for easy access
def get_config() -> SMCConfig:
    """Get the global SMC configuration instance"""
    return smc_config

def set_environment(env: str) -> SMCConfig:
    """Set environment and return new config instance"""
    global smc_config
    smc_config = SMCConfig(environment=env)
    return smc_config