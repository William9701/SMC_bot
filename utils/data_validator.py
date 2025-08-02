# utils/data_validator.py

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import logging
from dataclasses import dataclass
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ValidationSeverity(Enum):
    """Severity levels for validation issues"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class ValidationIssue:
    """Represents a data validation issue"""
    severity: ValidationSeverity
    category: str
    message: str
    affected_rows: List[int] = None
    details: Dict = None

class SMCDataValidator:
    """
    Comprehensive data validation for SMC analysis.
    Ensures data quality and integrity for accurate SMC calculations.
    """
    
    def __init__(self):
        # Validation thresholds (configurable)
        self.max_price_change_pct = 0.15  # 15% max price change per candle
        self.min_price_value = 0.0001     # Minimum valid price
        self.max_spread_pct = 0.05        # 5% max spread relative to price
        self.max_gap_duration_hours = 72  # Max acceptable gap in hours
        
        # Required columns for SMC analysis
        self.required_columns = ['open', 'high', 'low', 'close', 'volume']
        self.optional_columns = ['spread', 'real_volume']
        
    def validate_dataframe(self, df: pd.DataFrame, symbol: str = "UNKNOWN", 
                          timeframe: str = "UNKNOWN") -> Tuple[bool, List[ValidationIssue]]:
        """
        Comprehensive validation of OHLCV DataFrame for SMC analysis
        
        Args:
            df: DataFrame to validate
            symbol: Trading symbol for context
            timeframe: Timeframe for context
            
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        # Basic structure validation
        issues.extend(self._validate_structure(df))
        
        if not df.empty:
            # Price data validation
            issues.extend(self._validate_prices(df))
            
            # Volume validation
            issues.extend(self._validate_volume(df))
            
            # Time series validation
            issues.extend(self._validate_time_series(df, timeframe))
            
            # SMC-specific validation
            issues.extend(self._validate_smc_requirements(df))
            
            # Data continuity validation
            issues.extend(self._validate_continuity(df, timeframe))
        
        # Determine overall validity
        is_valid = not any(issue.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL] 
                          for issue in issues)
        
        # Log summary
        severity_counts = {}
        for issue in issues:
            severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1
        
        logger.info(f"Validation complete for {symbol} {timeframe}: "
                   f"{len(df)} rows, {len(issues)} issues, Valid: {is_valid}")
        
        if severity_counts:
            logger.info(f"Issue breakdown: {dict(severity_counts)}")
        
        return is_valid, issues
    
    def _validate_structure(self, df: pd.DataFrame) -> List[ValidationIssue]:
        """Validate basic DataFrame structure"""
        issues = []
        
        # Check if DataFrame is empty
        if df.empty:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.CRITICAL,
                category="structure",
                message="DataFrame is empty"
            ))
            return issues
        
        # Check for required columns
        missing_required = [col for col in self.required_columns if col not in df.columns]
        if missing_required:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.CRITICAL,
                category="structure",
                message=f"Missing required columns: {missing_required}"
            ))
        
        # Check for missing optional columns
        missing_optional = [col for col in self.optional_columns if col not in df.columns]
        if missing_optional:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                category="structure",
                message=f"Missing optional columns: {missing_optional}"
            ))
        
        # Check index type
        if not isinstance(df.index, pd.DatetimeIndex):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="structure",
                message="Index is not DatetimeIndex - required for time series analysis"
            ))
        
        return issues
    
    def _validate_prices(self, df: pd.DataFrame) -> List[ValidationIssue]:
        """Validate price data integrity"""
        issues = []
        
        price_columns = ['open', 'high', 'low', 'close']
        available_price_cols = [col for col in price_columns if col in df.columns]
        
        if not available_price_cols:
            return issues
        
        # Check for NaN values
        nan_mask = df[available_price_cols].isnull()
        if nan_mask.any().any():
            nan_rows = df[nan_mask.any(axis=1)].index.tolist()
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="prices",
                message=f"NaN values found in price data",
                affected_rows=nan_rows[:10]  # Limit to first 10 for readability
            ))
        
        # Check for zero or negative prices
        if len(available_price_cols) >= 4:  # Full OHLC available
            invalid_price_mask = (df[available_price_cols] <= self.min_price_value).any(axis=1)
            if invalid_price_mask.any():
                invalid_rows = df[invalid_price_mask].index.tolist()
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="prices",
                    message=f"Zero or negative prices found",
                    affected_rows=invalid_rows[:10]
                ))
        
        # Check OHLC relationships
        if all(col in df.columns for col in ['open', 'high', 'low', 'close']):
            # High should be >= Open, Low, Close
            high_invalid = ((df['high'] < df['open']) | 
                           (df['high'] < df['low']) | 
                           (df['high'] < df['close']))
            
            # Low should be <= Open, High, Close  
            low_invalid = ((df['low'] > df['open']) | 
                          (df['low'] > df['high']) | 
                          (df['low'] > df['close']))
            
            ohlc_invalid = high_invalid | low_invalid
            if ohlc_invalid.any():
                invalid_rows = df[ohlc_invalid].index.tolist()
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="prices",
                    message=f"Invalid OHLC relationships found",
                    affected_rows=invalid_rows[:10],
                    details={"high_invalid": high_invalid.sum(), "low_invalid": low_invalid.sum()}
                ))
        
        # Check for extreme price movements
        if 'close' in df.columns and len(df) > 1:
            price_changes = df['close'].pct_change().abs()
            extreme_changes = price_changes > self.max_price_change_pct
            if extreme_changes.any():
                extreme_rows = df[extreme_changes].index.tolist()
                max_change = price_changes.max()
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="prices",
                    message=f"Extreme price changes detected (max: {max_change:.2%})",
                    affected_rows=extreme_rows[:5],
                    details={"max_change": max_change, "threshold": self.max_price_change_pct}
                ))
        
        return issues
    
    def _validate_volume(self, df: pd.DataFrame) -> List[ValidationIssue]:
        """Validate volume data"""
        issues = []
        
        if 'volume' not in df.columns:
            return issues
        
        # Check for negative volume
        negative_volume = df['volume'] < 0
        if negative_volume.any():
            negative_rows = df[negative_volume].index.tolist()
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="volume",
                message="Negative volume values found",
                affected_rows=negative_rows[:10]
            ))
        
        # Check for NaN volume
        nan_volume = df['volume'].isnull()
        if nan_volume.any():
            nan_rows = df[nan_volume].index.tolist()
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category="volume",
                message="NaN volume values found",
                affected_rows=nan_rows[:10]
            ))
        
        # Check for zero volume (may be valid in some cases)
        zero_volume = df['volume'] == 0
        if zero_volume.any():
            zero_count = zero_volume.sum()
            zero_pct = (zero_count / len(df)) * 100
            severity = ValidationSeverity.WARNING if zero_pct < 5 else ValidationSeverity.ERROR
            issues.append(ValidationIssue(
                severity=severity,
                category="volume",
                message=f"Zero volume found in {zero_count} candles ({zero_pct:.1f}%)",
                details={"zero_count": zero_count, "percentage": zero_pct}
            ))
        
        return issues
    
    def _validate_time_series(self, df: pd.DataFrame, timeframe: str) -> List[ValidationIssue]:
        """Validate time series consistency"""
        issues = []
        
        if not isinstance(df.index, pd.DatetimeIndex) or len(df) < 2:
            return issues
        
        # Check for duplicate timestamps
        duplicates = df.index.duplicated()
        if duplicates.any():
            duplicate_times = df.index[duplicates].tolist()
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="time_series",
                message=f"Duplicate timestamps found",
                details={"count": duplicates.sum(), "examples": duplicate_times[:5]}
            ))
        
        # Check for proper chronological order
        if not df.index.is_monotonic_increasing:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="time_series",
                message="Data is not in chronological order"
            ))
        
        # Check for reasonable time gaps
        time_diffs = df.index.to_series().diff().dropna()
        if not time_diffs.empty:
            # Expected interval based on timeframe
            expected_intervals = {
                'M1': timedelta(minutes=1),
                'M5': timedelta(minutes=5),
                'M15': timedelta(minutes=15),
                'M30': timedelta(minutes=30),
                'H1': timedelta(hours=1),
                'H4': timedelta(hours=4),
                'D1': timedelta(days=1),
                'W1': timedelta(weeks=1)
            }
            
            expected_interval = expected_intervals.get(timeframe)
            if expected_interval:
                # Allow some tolerance for weekends and holidays
                max_gap = expected_interval * 10  # 10x normal interval
                large_gaps = time_diffs > max_gap
                if large_gaps.any():
                    gap_count = large_gaps.sum()
                    max_gap_duration = time_diffs.max()
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="time_series",
                        message=f"Large time gaps detected ({gap_count} gaps)",
                        details={
                            "max_gap": str(max_gap_duration),
                            "expected_interval": str(expected_interval),
                            "gap_count": gap_count
                        }
                    ))
        
        return issues
    
    def _validate_smc_requirements(self, df: pd.DataFrame) -> List[ValidationIssue]:
        """Validate SMC-specific requirements"""
        issues = []
        
        # Check minimum data requirements for SMC analysis
        min_candles_required = 50  # Minimum for basic SMC analysis
        if len(df) < min_candles_required:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category="smc",
                message=f"Insufficient data for SMC analysis (got {len(df)}, need {min_candles_required})",
                details={"current_count": len(df), "required_count": min_candles_required}
            ))
        
        # Check for sufficient price range variation
        if all(col in df.columns for col in ['high', 'low']):
            price_ranges = df['high'] - df['low']
            zero_range_count = (price_ranges == 0).sum()
            if zero_range_count > len(df) * 0.1:  # More than 10% zero-range candles
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="smc",
                    message=f"High number of zero-range candles ({zero_range_count})",
                    details={"zero_range_count": zero_range_count, "percentage": (zero_range_count/len(df))*100}
                ))
        
        # Validate spread data if available
        if 'spread' in df.columns:
            if 'close' in df.columns:
                spread_pct = (df['spread'] / df['close']).abs()
                high_spread = spread_pct > self.max_spread_pct
                if high_spread.any():
                    high_spread_count = high_spread.sum()
                    max_spread_pct = spread_pct.max()
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="smc",
                        message=f"High spreads detected ({high_spread_count} candles)",
                        details={
                            "max_spread_pct": f"{max_spread_pct:.2%}",
                            "threshold": f"{self.max_spread_pct:.2%}",
                            "affected_count": high_spread_count
                        }
                    ))
        
        return issues
    
    def _validate_continuity(self, df: pd.DataFrame, timeframe: str) -> List[ValidationIssue]:
        """Validate data continuity for SMC analysis"""
        issues = []
        
        if len(df) < 2:
            return issues
        
        # Check for data gaps that might affect SMC analysis
        # This is particularly important for structure analysis
        
        # Weekend gaps are normal for Forex, but large weekday gaps are concerning
        time_diffs = df.index.to_series().diff().dropna()
        
        if not time_diffs.empty:
            # Define normal intervals
            normal_intervals = {
                'M1': timedelta(minutes=1),
                'M5': timedelta(minutes=5),
                'M15': timedelta(minutes=15),
                'M30': timedelta(minutes=30),
                'H1': timedelta(hours=1),
                'H4': timedelta(hours=4),
                'D1': timedelta(days=1),
                'W1': timedelta(weeks=1)
            }
            
            normal_interval = normal_intervals.get(timeframe, timedelta(hours=1))
            
            # Identify significant gaps (more than 3x normal interval)
            significant_gaps = time_diffs > (normal_interval * 3)
            if significant_gaps.any():
                gap_count = significant_gaps.sum()
                avg_gap = time_diffs[significant_gaps].mean()
                
                # Determine severity based on gap frequency
                gap_frequency = gap_count / len(df)
                severity = ValidationSeverity.INFO if gap_frequency < 0.01 else ValidationSeverity.WARNING
                
                issues.append(ValidationIssue(
                    severity=severity,
                    category="continuity",
                    message=f"Data gaps detected ({gap_count} gaps)",
                    details={
                        "gap_count": gap_count,
                        "avg_gap_duration": str(avg_gap),
                        "gap_frequency": f"{gap_frequency:.2%}"
                    }
                ))
        
        return issues
    
    def clean_data(self, df: pd.DataFrame, fix_issues: bool = True) -> Tuple[pd.DataFrame, List[str]]:
        """
        Clean data by fixing common issues
        
        Args:
            df: DataFrame to clean
            fix_issues: Whether to attempt automatic fixes
            
        Returns:
            Tuple of (cleaned_df, list_of_fixes_applied)
        """
        if df.empty:
            return df, []
        
        cleaned_df = df.copy()
        fixes_applied = []
        
        if not fix_issues:
            return cleaned_df, fixes_applied
        
        # Remove duplicate timestamps
        if cleaned_df.index.duplicated().any():
            initial_count = len(cleaned_df)
            cleaned_df = cleaned_df[~cleaned_df.index.duplicated(keep='first')]
            removed_count = initial_count - len(cleaned_df)
            fixes_applied.append(f"Removed {removed_count} duplicate timestamps")
        
        # Sort by timestamp
        if not cleaned_df.index.is_monotonic_increasing:
            cleaned_df = cleaned_df.sort_index()
            fixes_applied.append("Sorted data chronologically")
        
        # Fix invalid OHLC relationships
        if all(col in cleaned_df.columns for col in ['open', 'high', 'low', 'close']):
            # Ensure high is the maximum
            cleaned_df['high'] = cleaned_df[['open', 'high', 'low', 'close']].max(axis=1)
            # Ensure low is the minimum
            cleaned_df['low'] = cleaned_df[['open', 'high', 'low', 'close']].min(axis=1)
            fixes_applied.append("Fixed OHLC relationships")
        
        # Remove rows with all NaN price values
        price_columns = ['open', 'high', 'low', 'close']
        available_price_cols = [col for col in price_columns if col in cleaned_df.columns]
        
        if available_price_cols:
            initial_count = len(cleaned_df)
            cleaned_df = cleaned_df.dropna(subset=available_price_cols, how='all')
            removed_count = initial_count - len(cleaned_df)
            if removed_count > 0:
                fixes_applied.append(f"Removed {removed_count} rows with all NaN prices")
        
        # Forward fill minor gaps in volume
        if 'volume' in cleaned_df.columns:
            volume_na_count = cleaned_df['volume'].isna().sum()
            if volume_na_count > 0:
                cleaned_df['volume'] = cleaned_df['volume'].fillna(method='ffill')
                fixes_applied.append(f"Forward filled {volume_na_count} missing volume values")
        
        # Set negative volumes to 0
        if 'volume' in cleaned_df.columns:
            negative_volume_count = (cleaned_df['volume'] < 0).sum()
            if negative_volume_count > 0:
                cleaned_df.loc[cleaned_df['volume'] < 0, 'volume'] = 0
                fixes_applied.append(f"Fixed {negative_volume_count} negative volume values")
        
        return cleaned_df, fixes_applied
    
    def get_data_quality_score(self, issues: List[ValidationIssue]) -> float:
        """
        Calculate a data quality score based on validation issues
        
        Args:
            issues: List of validation issues
            
        Returns:
            Quality score between 0 and 1 (1 = perfect quality)
        """
        if not issues:
            return 1.0
        
        # Weight penalties by severity
        severity_weights = {
            ValidationSeverity.INFO: 0.02,
            ValidationSeverity.WARNING: 0.1,
            ValidationSeverity.ERROR: 0.3,
            ValidationSeverity.CRITICAL: 0.8
        }
        
        total_penalty = sum(severity_weights.get(issue.severity, 0.1) for issue in issues)
        
        # Cap the penalty at 1.0 and convert to quality score
        quality_score = max(0.0, 1.0 - min(1.0, total_penalty))
        
        return quality_score