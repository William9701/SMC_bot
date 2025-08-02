# tests/test_phase1.py

import unittest
import pandas as pd
import numpy as np
import MetaTrader5 as mt5
from datetime import datetime, timedelta
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from services.timeframe_service import SMCTimeframeService, TimeframeType
from utils.data_validator import SMCDataValidator, ValidationSeverity
from config.smc_config import SMCConfig, get_config
from services.market_data_service import SMCMarketDataService


class TestPhase1Integration(unittest.TestCase):
    """
    Comprehensive test suite for Phase 1 components.
    Tests all services with real MT5 data and synthetic data.
    """
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment once for all tests"""
        print("\n" + "="*60)
        print("PHASE 1 TESTING - SMC Bot Foundation")
        print("="*60)
        
        # Initialize services
        cls.market_data_service = SMCMarketDataService()
        cls.timeframe_service = SMCTimeframeService()
        cls.data_validator = SMCDataValidator()
        cls.config = get_config()
        
        # Test symbols and timeframes
        cls.test_symbols = ["EURUSD", "GBPUSD", "USDJPY"]
        cls.test_timeframes = [
            mt5.TIMEFRAME_M15, 
            mt5.TIMEFRAME_M30, 
            mt5.TIMEFRAME_H1, 
            mt5.TIMEFRAME_H4
        ]
        
        # Initialize MT5 connection
        cls.mt5_connected = cls.market_data_service.initialize()
        if not cls.mt5_connected:
            print("WARNING: MT5 connection failed. Some tests will be skipped.")
        
        print(f"MT5 Connection: {'✓ Connected' if cls.mt5_connected else '✗ Failed'}")
        print(f"Test Symbols: {cls.test_symbols}")
        print(f"Test Timeframes: {[cls._tf_name(tf) for tf in cls.test_timeframes]}")
    
    @classmethod
    def tearDownClass(cls):
        """Clean up after all tests"""
        if hasattr(cls, 'market_data_service'):
            cls.market_data_service.shutdown()
        print("\n" + "="*60)
        print("PHASE 1 TESTING COMPLETE")
        print("="*60)
    
    @staticmethod
    def _tf_name(timeframe):
        """Helper to get timeframe name"""
        names = {
            mt5.TIMEFRAME_M15: "M15",
            mt5.TIMEFRAME_M30: "M30", 
            mt5.TIMEFRAME_H1: "H1",
            mt5.TIMEFRAME_H4: "H4"
        }
        return names.get(timeframe, f"TF_{timeframe}")
    
    def _create_synthetic_data(self, num_candles=100, start_price=1.1000) -> pd.DataFrame:
        """Create synthetic OHLCV data for testing"""
        dates = pd.date_range(
            start=datetime.now() - timedelta(hours=num_candles),
            periods=num_candles,
            freq='H'
        )
        
        # Generate realistic price movement
        np.random.seed(42)  # For reproducible tests
        price_changes = np.random.normal(0, 0.001, num_candles)
        closes = start_price + np.cumsum(price_changes)
        
        # Generate OHLC from closes
        opens = np.roll(closes, 1)
        opens[0] = start_price
        
        # Add some noise for highs and lows
        highs = closes + np.abs(np.random.normal(0, 0.0005, num_candles))
        lows = closes - np.abs(np.random.normal(0, 0.0005, num_candles))
        
        # Ensure OHLC consistency
        highs = np.maximum.reduce([opens, highs, lows, closes])
        lows = np.minimum.reduce([opens, highs, lows, closes])
        
        df = pd.DataFrame({
            'open': opens,
            'high': highs,
            'low': lows,
            'close': closes,
            'volume': np.random.randint(100, 1000, num_candles),
            'spread': np.random.uniform(0.00015, 0.00025, num_candles),
            'real_volume': np.random.randint(1000, 5000, num_candles)
        }, index=dates)
        
        return df

class TestMarketDataService(TestPhase1Integration):
    """Test SMC Market Data Service functionality"""
    
    def test_01_service_initialization(self):
        """Test service initialization and shutdown"""
        print("\n--- Testing Market Data Service Initialization ---")
        
        # Test initialization
        self.assertTrue(hasattr(self.market_data_service, 'mt5_fetcher'))
        self.assertEqual(self.market_data_service.initialized, self.mt5_connected)
        
        # Test configuration access
        self.assertIsNotNone(self.market_data_service.volume_threshold_multiplier)
        self.assertGreater(self.market_data_service.gap_threshold_pips, 0)
        
        print(f"✓ Service initialized: {self.market_data_service.initialized}")
        print(f"✓ Volume threshold: {self.market_data_service.volume_threshold_multiplier}")
        print(f"✓ Gap threshold: {self.market_data_service.gap_threshold_pips} pips")
    
    def test_02_data_fetching(self):
        """Test data fetching from MT5"""
        if not self.mt5_connected:
            self.skipTest("MT5 not connected")
        print("\n--- Testing Data Fetching ---")
        
        for symbol in self.test_symbols[:2]:  # Test first 2 symbols
            for timeframe in self.test_timeframes[:2]:  # Test first 2 timeframes
                tf_name = self._tf_name(timeframe)
                print(f"Testing {symbol} {tf_name}...")
                
                df = self.market_data_service.get_ohlcv_data(
                    symbol=symbol,
                    timeframe=timeframe,
                    num_candles=100,
                    enhance_for_smc=True
                )
                
                # Basic validation
                self.assertFalse(df.empty, f"No data for {symbol} {tf_name}")
                self.assertGreater(len(df), 50, f"Insufficient data for {symbol} {tf_name}")
                
                # Check SMC enhancements
                smc_columns = ['body_size', 'upper_wick', 'lower_wick', 'is_bullish', 
                              'is_bearish', 'is_high_volume', 'symbol', 'timeframe']
                for col in smc_columns:
                    self.assertIn(col, df.columns, f"Missing SMC column {col}")
                
                # Check data types
                self.assertTrue(pd.api.types.is_datetime64_any_dtype(df.index))
                self.assertEqual(df['symbol'].iloc[0], symbol)
                self.assertEqual(df['timeframe'].iloc[0], tf_name)
                
                print(f"  ✓ Retrieved {len(df)} candles")
                print(f"  ✓ All SMC columns present")
                print(f"  ✓ Data types correct")
    
    def test_03_data_enhancement(self):
        """Test SMC data enhancement functionality"""
        print("\n--- Testing Data Enhancement ---")
        
        # Create synthetic data
        synthetic_df = self._create_synthetic_data(100)
        
        # Test enhancement
        enhanced_df = self.market_data_service._enhance_data_for_smc(
            synthetic_df, "TESTPAIR", mt5.TIMEFRAME_H1
        )
        
        # Check all enhancements are present
        expected_columns = [
            'body_size', 'upper_wick', 'lower_wick', 'total_range',
            'upper_wick_ratio', 'lower_wick_ratio', 'body_ratio',
            'is_bullish', 'is_bearish', 'is_doji', 'is_high_volume',
            'gap_up', 'gap_down', 'has_gap', 'symbol', 'timeframe', 'is_valid_smc'
        ]
        
        for col in expected_columns:
            self.assertIn(col, enhanced_df.columns, f"Missing enhancement: {col}")
        
        # Test calculations
        self.assertTrue((enhanced_df['body_size'] >= 0).all(), "Invalid body size")
        self.assertTrue((enhanced_df['total_range'] >= 0).all(), "Invalid total range")
        self.assertTrue(((enhanced_df['upper_wick_ratio'] >= 0) & 
                        (enhanced_df['upper_wick_ratio'] <= 1)).all(), "Invalid wick ratio")
        
        # Test logical consistency
        bullish_count = enhanced_df['is_bullish'].sum()
        bearish_count = enhanced_df['is_bearish'].sum()
        doji_count = enhanced_df['is_doji'].sum()
        
        print(f"✓ Bullish candles: {bullish_count}")
        print(f"✓ Bearish candles: {bearish_count}")
        print(f"✓ Doji candles: {doji_count}")
        print(f"✓ All enhancement columns present")
    
    def test_04_data_validation_integration(self):
        """Test integration with data validator"""
        print("\n--- Testing Data Validation Integration ---")
        
        # Test with good data
        good_data = self._create_synthetic_data(100)
        is_valid, issues = self.market_data_service.validate_data_integrity(good_data, "TESTPAIR")
        
        print(f"Good data validation: {is_valid}")
        print(f"Issues found: {len(issues)}")
        
        # Test with problematic data
        bad_data = good_data.copy()
        bad_data.loc[bad_data.index[5], 'high'] = bad_data.loc[bad_data.index[5], 'low'] - 0.001  # Invalid OHLC
        bad_data.loc[bad_data.index[10], 'close'] = np.nan  # NaN value
        
        is_valid_bad, issues_bad = self.market_data_service.validate_data_integrity(bad_data, "TESTPAIR")
        
        self.assertFalse(is_valid_bad, "Should detect problematic data")
        self.assertGreater(len(issues_bad), 0, "Should find issues")
        
        print(f"Bad data validation: {is_valid_bad}")
        print(f"Issues found: {len(issues_bad)}")
        
        for issue in issues_bad[:3]:  # Show first 3 issues
            print(f"  - {issue}")
    
    def test_05_caching_functionality(self):
        """Test data caching functionality"""
        print("\n--- Testing Caching Functionality ---")
        
        # Clear cache first
        self.market_data_service.clear_cache()
        
        cache_info = self.market_data_service.get_cache_info()
        self.assertEqual(cache_info['cache_size'], 0, "Cache should be empty")
        
        # Create and cache some data
        synthetic_data = self._create_synthetic_data(50)
        cache_key = "TESTPAIR_1_50"
        self.market_data_service.data_cache[cache_key] = synthetic_data
        
        # Test cache retrieval
        cached_data = self.market_data_service.get_cached_data("TESTPAIR", 1, 50)
        self.assertIsNotNone(cached_data, "Should retrieve cached data")
        self.assertEqual(len(cached_data), 50, "Cached data length mismatch")
        
        cache_info = self.market_data_service.get_cache_info()
        self.assertEqual(cache_info['cache_size'], 1, "Cache size should be 1")
        
        print(f"✓ Cache functionality working")
        print(f"✓ Cache size: {cache_info['cache_size']}")

class TestTimeframeService(TestPhase1Integration):
    """Test SMC Timeframe Service functionality"""
    
    def test_01_timeframe_info(self):
        """Test timeframe information retrieval"""
        print("\n--- Testing Timeframe Information ---")
        
        for timeframe in self.test_timeframes:
            tf_info = self.timeframe_service.get_timeframe_info(timeframe)
            
            self.assertIsNotNone(tf_info, f"No info for timeframe {timeframe}")
            self.assertIsInstance(tf_info.type, TimeframeType)
            self.assertGreater(tf_info.minutes, 0)
            
            print(f"✓ {tf_info.name}: {tf_info.minutes} min, Type: {tf_info.type.value}")
    
    def test_02_timeframe_relationships(self):
        """Test HTF/LTF relationships"""
        print("\n--- Testing Timeframe Relationships ---")
        
        # Test higher timeframe
        higher_h1 = self.timeframe_service.get_higher_timeframe(mt5.TIMEFRAME_H1)
        self.assertEqual(higher_h1, mt5.TIMEFRAME_H4)
        
        # Test lower timeframe
        lower_h4 = self.timeframe_service.get_lower_timeframe(mt5.TIMEFRAME_H4)
        self.assertEqual(lower_h4, mt5.TIMEFRAME_H1)
        
        # Test validation
        valid_rel = self.timeframe_service.validate_timeframe_relationship(
            mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1
        )
        self.assertTrue(valid_rel, "H4->H1 should be valid relationship")
        
        invalid_rel = self.timeframe_service.validate_timeframe_relationship(
            mt5.TIMEFRAME_H1, mt5.TIMEFRAME_H4
        )
        self.assertFalse(invalid_rel, "H1->H4 should be invalid relationship")
        
        # Test ratio calculation
        ratio = self.timeframe_service.calculate_timeframe_ratio(
            mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1
        )
        self.assertEqual(ratio, 4, "H4:H1 ratio should be 4")
        
        print(f"✓ HTF/LTF relationships working")
        print(f"✓ H4:H1 ratio = {ratio}")
    
    def test_03_smc_combinations(self):
        """Test SMC timeframe combinations"""
        print("\n--- Testing SMC Timeframe Combinations ---")
        
        # Test M30 combination
        m30_combo = self.timeframe_service.get_smc_timeframe_set(mt5.TIMEFRAME_M30)
        
        self.assertIn('structure', m30_combo)
        self.assertIn('trend', m30_combo)
        self.assertIn('entry_lower', m30_combo)
        
        self.assertIn(mt5.TIMEFRAME_H4, m30_combo['structure'])
        self.assertIn(mt5.TIMEFRAME_D1, m30_combo['trend'])
        self.assertIn(mt5.TIMEFRAME_M15, m30_combo['entry_lower'])
        
        print(f"✓ M30 Structure TFs: {[self._tf_name(tf) for tf in m30_combo['structure']]}")
        print(f"✓ M30 Trend TFs: {[self._tf_name(tf) for tf in m30_combo['trend']]}")
        print(f"✓ M30 Entry TFs: {[self._tf_name(tf) for tf in m30_combo['entry_lower']]}")
    
    def test_04_timeframe_alignment(self):
        """Test timeframe data alignment"""
        print("\n--- Testing Timeframe Alignment ---")
        
        # Create synthetic data for two timeframes
        htf_data = self._create_synthetic_data(50, 1.1000)  # H4 data
        ltf_data = self._create_synthetic_data(200, 1.1000)  # H1 data (4x more candles)
        
        # Test alignment
        aligned_htf, aligned_ltf = self.timeframe_service.align_timeframes(
            htf_data, ltf_data, mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1
        )
        
        self.assertFalse(aligned_htf.empty, "Aligned HTF data should not be empty")
        self.assertFalse(aligned_ltf.empty, "Aligned LTF data should not be empty")
        
        # Test alignment detection
        alignment_info = self.timeframe_service.detect_timeframe_alignment(
            aligned_htf, aligned_ltf, mt5.TIMEFRAME_H4, mt5.TIMEFRAME_H1
        )
        
        self.assertTrue(alignment_info['is_valid_relationship'])
        self.assertEqual(alignment_info['ratio'], 4)
        self.assertGreater(alignment_info['alignment_quality'], 0)
        
        print(f"✓ Alignment quality: {alignment_info['alignment_quality']:.2f}")
        print(f"✓ HTF candles: {alignment_info['htf_candles']}")
        print(f"✓ LTF candles: {alignment_info['ltf_candles']}")
        print(f"✓ Expected ratio: {alignment_info['ratio']}")
    
    def test_05_candle_recommendations(self):
        """Test recommended candle counts"""
        print("\n--- Testing Candle Recommendations ---")
        
        for timeframe in self.test_timeframes:
            tf_name = self._tf_name(timeframe)
            
            structure_count = self.timeframe_service.get_recommended_candle_count(
                timeframe, "structure"
            )
            entry_count = self.timeframe_service.get_recommended_candle_count(
                timeframe, "entry"
            )
            backtest_count = self.timeframe_service.get_recommended_candle_count(
                timeframe, "backtest"
            )
            
            # Validate recommendations make sense
            self.assertGreater(structure_count, entry_count, 
                             f"Structure should need more candles than entry for {tf_name}")
            self.assertGreater(entry_count, 0, f"Entry count should be positive for {tf_name}")
            
            print(f"✓ {tf_name}: Structure={structure_count}, Entry={entry_count}, Backtest={backtest_count}")

class TestDataValidator(TestPhase1Integration):
    """Test SMC Data Validator functionality"""
    
    def test_01_basic_validation(self):
        """Test basic data validation"""
        print("\n--- Testing Basic Data Validation ---")
        
        # Test with good data
        good_data = self._create_synthetic_data(100)
        is_valid, issues = self.data_validator.validate_dataframe(good_data, "TESTPAIR", "H1")
        
        self.assertTrue(is_valid, "Good data should validate successfully")
        
        # Filter only serious issues
        serious_issues = [issue for issue in issues 
                         if issue.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL]]
        self.assertEqual(len(serious_issues), 0, "Good data should have no serious issues")
        
        print(f"✓ Good data validation: {is_valid}")
        print(f"✓ Total issues: {len(issues)}")
        print(f"✓ Serious issues: {len(serious_issues)}")
    
    def test_02_problematic_data_detection(self):
        """Test detection of various data problems"""
        print("\n--- Testing Problematic Data Detection ---")
        
        # Create data with various issues
        bad_data = self._create_synthetic_data(50)
        
        # Introduce problems
        bad_data.loc[bad_data.index[5], 'high'] = bad_data.loc[bad_data.index[5], 'low'] - 0.001  # Invalid OHLC
        bad_data.loc[bad_data.index[10], 'close'] = np.nan  # NaN price
        bad_data.loc[bad_data.index[15], 'volume'] = -100  # Negative volume
        bad_data.loc[bad_data.index[20], 'close'] = bad_data.loc[bad_data.index[19], 'close'] * 1.5  # Extreme change
        
        is_valid, issues = self.data_validator.validate_dataframe(bad_data, "TESTPAIR", "H1")
        
        self.assertFalse(is_valid, "Problematic data should fail validation")
        self.assertGreater(len(issues), 0, "Should detect multiple issues")
        
        # Check for specific issue types
        issue_categories = [issue.category for issue in issues]
        self.assertIn('prices', issue_categories, "Should detect price issues")
        self.assertIn('volume', issue_categories, "Should detect volume issues")
        
        print(f"✓ Problematic data validation: {is_valid}")
        print(f"✓ Issues detected: {len(issues)}")
        
        for issue in issues:
            print(f"  - {issue.severity.value.upper()}: {issue.message}")
    
    def test_03_data_cleaning(self):
        """Test data cleaning functionality"""
        print("\n--- Testing Data Cleaning ---")
        
        # Create dirty data
        dirty_data = self._create_synthetic_data(50)
        
        # Add problems
        dirty_data.loc[dirty_data.index[5], 'volume'] = -50  # Negative volume
        dirty_data.loc[dirty_data.index[10], 'volume'] = np.nan  # NaN volume
        dirty_data = pd.concat([dirty_data, dirty_data.iloc[[0]]])  # Duplicate row
        
        original_length = len(dirty_data)
        
        # Clean the data
        cleaned_data, fixes = self.data_validator.clean_data(dirty_data, fix_issues=True)
        
        self.assertLessEqual(len(cleaned_data), original_length, "Cleaning should remove/fix rows")
        self.assertGreater(len(fixes), 0, "Should report fixes applied")
        
        # Validate cleaned data is better
        is_valid_dirty, issues_dirty = self.data_validator.validate_dataframe(dirty_data, "TEST", "H1")
        is_valid_clean, issues_clean = self.data_validator.validate_dataframe(cleaned_data, "TEST", "H1")
        
        self.assertLessEqual(len(issues_clean), len(issues_dirty), "Cleaned data should have fewer issues")
        
        print(f"✓ Original length: {original_length}, Cleaned length: {len(cleaned_data)}")
        print(f"✓ Fixes applied: {len(fixes)}")
        for fix in fixes:
            print(f"  - {fix}")
    
    def test_04_quality_scoring(self):
        """Test data quality scoring"""
        print("\n--- Testing Quality Scoring ---")
        
        # Test perfect data
        perfect_data = self._create_synthetic_data(100)
        _, perfect_issues = self.data_validator.validate_dataframe(perfect_data, "PERFECT", "H1")
        perfect_score = self.data_validator.get_data_quality_score(perfect_issues)
        
        # Test problematic data
        bad_data = perfect_data.copy()
        bad_data.loc[bad_data.index[5], 'high'] = bad_data.loc[bad_data.index[5], 'low'] - 0.001
        bad_data.loc[bad_data.index[10], 'close'] = np.nan
        
        _, bad_issues = self.data_validator.validate_dataframe(bad_data, "BAD", "H1")
        bad_score = self.data_validator.get_data_quality_score(bad_issues)
        
        self.assertGreaterEqual(perfect_score, bad_score, "Perfect data should score higher")
        self.assertGreaterEqual(perfect_score, 0.8, "Perfect data should score well")
        self.assertLessEqual(bad_score, 0.9, "Bad data should score lower")
        
        print(f"✓ Perfect data score: {perfect_score:.3f}")
        print(f"✓ Problematic data score: {bad_score:.3f}")

class TestSMCConfig(TestPhase1Integration):
    """Test SMC Configuration functionality"""
    
    def test_01_config_loading(self):
        """Test configuration loading"""
        print("\n--- Testing Configuration Loading ---")
        
        self.assertIsNotNone(self.config.timeframes)
        self.assertIsNotNone(self.config.symbols)
        self.assertIsNotNone(self.config.analysis)
        
        # Test timeframe configs
        m15_config = self.config.get_timeframe_config(mt5.TIMEFRAME_M15)
        self.assertIsNotNone(m15_config)
        self.assertEqual(m15_config.name, "M15")
        self.assertGreater(m15_config.analysis_candles, 0)
        
        print(f"✓ Loaded {len(self.config.timeframes)} timeframe configs")
        print(f"✓ Loaded {len(self.config.symbols)} symbol configs")
        print(f"✓ M15 analysis candles: {m15_config.analysis_candles}")
    
    def test_02_symbol_configuration(self):
        """Test symbol-specific configuration"""
        print("\n--- Testing Symbol Configuration ---")
        
        for symbol in self.test_symbols:
            symbol_config = self.config.get_symbol_config(symbol)
            self.assertIsNotNone(symbol_config, f"No config for {symbol}")
            
            pip_value = self.config.get_pip_value(symbol)
            min_stop = self.config.get_min_stop_distance(symbol)
            
            self.assertGreater(pip_value, 0, f"Invalid pip value for {symbol}")
            self.assertGreater(min_stop, 0, f"Invalid min stop for {symbol}")
            
            print(f"✓ {symbol}: Pip={pip_value}, MinStop={min_stop}")
    
    def test_03_multi_timeframe_config(self):
        """Test multi-timeframe configuration"""
        print("\n--- Testing Multi-Timeframe Configuration ---")
        
        for primary_tf in [mt5.TIMEFRAME_M15, mt5.TIMEFRAME_M30, mt5.TIMEFRAME_H1]:
            tf_name = self._tf_name(primary_tf)
            mtf_config = self.config.get_multi_tf_config(primary_tf)
            
            self.assertIn('structure_tf', mtf_config, f"No structure TFs for {tf_name}")
            self.assertIn('trend_tf', mtf_config, f"No trend TFs for {tf_name}")

            print(f"✓ {tf_name} structure TFs: {len(mtf_config.get('structure_tf', []))}")
            print(f"✓ {tf_name} trend TFs: {len(mtf_config.get('trend_tf', []))}")

    def test_04_config_validation(self):
        """Test configuration validation"""
        print("\n--- Testing Configuration Validation ---")
        
        validation_issues = self.config.validate_config()
        
        # Should have minimal issues in default config
        self.assertLessEqual(len(validation_issues), 2, "Default config should be mostly valid")
        
        print(f"✓ Validation issues: {len(validation_issues)}")
        for issue in validation_issues:
            print(f"  - {issue}")
    
    def test_05_environment_configs(self):
        """Test different environment configurations"""
        print("\n--- Testing Environment Configurations ---")
        
        # Test development config
        from config.smc_config import set_environment
        
        dev_config = set_environment("development")
        self.assertEqual(dev_config.environment, "development")
        self.assertEqual(dev_config.analysis.max_risk_per_trade, 0.01)  # Dev has lower risk
        
        # Test production config
        prod_config = set_environment("production")
        self.assertEqual(prod_config.environment, "production")
        self.assertGreaterEqual(prod_config.data_quality["min_data_quality_score"], 0.8)
        
        print(f"✓ Dev risk per trade: {dev_config.analysis.max_risk_per_trade}")
        print(f"✓ Prod data quality threshold: {prod_config.data_quality['min_data_quality_score']}")

class TestIntegration(TestPhase1Integration):
    """Integration tests combining multiple services"""
    
    def test_01_full_data_pipeline(self):
        """Test complete data pipeline from MT5 to validation"""
        if not self.mt5_connected:
            self.skipTest("MT5 not connected")
        print("\n--- Testing Full Data Pipeline ---")
        
        symbol = "EURUSD"
        timeframe = mt5.TIMEFRAME_H1
        
        # Step 1: Fetch data
        df = self.market_data_service.get_ohlcv_data(symbol, timeframe, 200, enhance_for_smc=True)
        self.assertFalse(df.empty, "Should fetch data successfully")
        
        # Step 2: Validate data
        is_valid, issues = self.data_validator.validate_dataframe(df, symbol, "H1")
        quality_score = self.data_validator.get_data_quality_score(issues)
        
        # Step 3: Check against config thresholds
        min_quality = self.config.data_quality["min_data_quality_score"]
        meets_threshold = quality_score >= min_quality
        
        print(f"✓ Data fetched: {len(df)} candles")
        print(f"✓ Data valid: {is_valid}")
        print(f"✓ Quality score: {quality_score:.3f}")
        print(f"✓ Meets threshold ({min_quality}): {meets_threshold}")
        
        # Should generally meet quality requirements for major pairs
        self.assertGreater(quality_score, 0.6, "Quality should be reasonable for major pairs")
    
    def test_02_multi_timeframe_coordination(self):
        """Test coordination between timeframe service and data service"""
        print("\n--- Testing Multi-Timeframe Coordination ---")
        
        primary_tf = mt5.TIMEFRAME_M30
        
        # Get recommended timeframes
        mtf_config = self.timeframe_service.get_smc_timeframe_set(primary_tf)
        higher_tf = self.timeframe_service.get_higher_timeframe(primary_tf)
        
        # Get recommended candle counts
        primary_candles = self.timeframe_service.get_recommended_candle_count(primary_tf, "structure")
        higher_candles = self.timeframe_service.get_recommended_candle_count(higher_tf, "structure") if higher_tf else 0
        
        # Validate relationships
        if higher_tf:
            ratio = self.timeframe_service.calculate_timeframe_ratio(higher_tf, primary_tf)
            self.assertGreater(ratio, 1, "Higher TF should have larger ratio")
        
        print(f"✓ Primary TF: {self._tf_name(primary_tf)} ({primary_candles} candles)")
        print(f"✓ Higher TF: {self._tf_name(higher_tf) if higher_tf else 'None'} ({higher_candles} candles)")
        print(f"✓ Structure TFs: {[self._tf_name(tf) for tf in mtf_config.get('structure', [])]}")
        print(f"✓ Trend TFs: {[self._tf_name(tf) for tf in mtf_config.get('trend', [])]}")
    
    def test_03_configuration_integration(self):
        """Test integration between config and other services"""
        print("\n--- Testing Configuration Integration ---")
        
        # Test that services can access config parameters
        symbol = "EURUSD"
        timeframe = mt5.TIMEFRAME_H1
        
        # Get config values
        analysis_candles = self.config.get_analysis_candles(timeframe)
        pip_value = self.config.get_pip_value(symbol)
        min_quality = self.config.data_quality["min_data_quality_score"]
        
        # Validate config values are reasonable
        self.assertGreater(analysis_candles, 50, "Should need reasonable number of candles")
        self.assertGreater(pip_value, 0, "Pip value should be positive")
        self.assertLessEqual(min_quality, 1.0, "Quality score should be <= 1.0")
        
        # Test config can be used by validator
        self.data_validator.min_price_value = pip_value / 10  # Set based on symbol
        
        print(f"✓ {symbol} analysis candles: {analysis_candles}")
        print(f"✓ {symbol} pip value: {pip_value}")
        print(f"✓ Min quality threshold: {min_quality}")

def run_phase1_tests():
    """Run all Phase 1 tests with comprehensive reporting"""
    
    # Create test suite
    test_classes = [
        TestMarketDataService,
        TestTimeframeService,
        TestDataValidator,
        TestSMCConfig,
        TestIntegration
    ]
    
    suite = unittest.TestSuite()
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    # Run tests with detailed output
    runner = unittest.TextTestRunner(
        verbosity=2,
        stream=sys.stdout,
        descriptions=True,
        failfast=False
    )
    
    print("\n" + "="*80)
    print("STARTING PHASE 1 COMPREHENSIVE TEST SUITE")
    print("="*80)
    
    result = runner.run(suite)
    
    # Print summary
    print("\n" + "="*80)
    print("PHASE 1 TEST SUMMARY")
    print("="*80)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print("\nFAILURES:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback.split(chr(10))[-2]}")
    
    if result.errors:
        print("\nERRORS:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback.split(chr(10))[-2]}")
    
    success = len(result.failures) == 0 and len(result.errors) == 0
    
    print("\n" + "="*80)
    print(f"PHASE 1: {'✓ PASSED' if success else '✗ FAILED'}")
    print("="*80)
    
    return success

if __name__ == "__main__":
    success = run_phase1_tests()
    sys.exit(0 if success else 1)