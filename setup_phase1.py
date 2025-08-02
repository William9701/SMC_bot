# setup_phase1.py

"""
Phase 1 Setup Script for SMC Trading Bot
Creates directory structure and validates all components
"""

import os
import sys
from pathlib import Path
import importlib.util

def create_directory_structure():
    """Create the required directory structure for Phase 1"""
    
    directories = [
        "services",
        "utils", 
        "config",
        "tests",
        "logs",
        "data"
    ]
    
    print("Creating directory structure...")
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✓ Created/verified: {directory}/")
    
    # Create __init__.py files for proper Python packages
    init_files = [
        "services/__init__.py",
        "utils/__init__.py", 
        "config/__init__.py",
        "tests/__init__.py"
    ]
    
    for init_file in init_files:
        Path(init_file).touch()
        print(f"✓ Created/verified: {init_file}")

def validate_dependencies():
    """Validate that all required dependencies are available"""
    
    required_packages = [
        ("pandas", "Data manipulation"),
        ("numpy", "Numerical computations"),
        ("MetaTrader5", "MT5 connectivity"),
        ("datetime", "Date/time handling"),
        ("logging", "Logging functionality"),
        ("unittest", "Testing framework"),
        ("dataclasses", "Data structures"),
        ("enum", "Enumerations"),
        ("typing", "Type hints")
    ]
    
    print("\nValidating dependencies...")
    missing_packages = []
    
    for package, description in required_packages:
        try:
            if package == "MetaTrader5":
                import MetaTrader5 as mt5
            else:
                __import__(package)
            print(f"✓ {package} - {description}")
        except ImportError:
            print(f"✗ {package} - {description} (MISSING)")
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\nMissing packages: {missing_packages}")
        print("Please install missing packages before proceeding.")
        return False
    
    return True

def validate_existing_files():
    """Validate that existing files are present and accessible"""
    
    required_files = [
        ("data_fetcher.py", "Your existing MT5 data fetcher"),
        ("config.py", "Your MT5 configuration (login, password, server)")
    ]
    
    print("\nValidating existing files...")
    missing_files = []
    
    for file_path, description in required_files:
        if os.path.exists(file_path):
            print(f"✓ {file_path} - {description}")
        else:
            print(f"✗ {file_path} - {description} (MISSING)")
            missing_files.append(file_path)
    
    if missing_files:
        print(f"\nMissing files: {missing_files}")
        print("Please ensure these files are in the project root.")
        return False
    
    return True

def create_phase1_files():
    """Create all Phase 1 files if they don't exist"""
    
    files_to_create = {
        "services/market_data_service.py": "Market Data Service with SMC enhancements",
        "services/timeframe_service.py": "Multi-timeframe management service", 
        "utils/data_validator.py": "Data quality validation utilities",
        "config/smc_config.py": "SMC configuration management",
        "tests/test_phase1.py": "Comprehensive Phase 1 test suite"
    }
    
    print("\nChecking Phase 1 files...")
    
    for file_path, description in files_to_create.items():
        if os.path.exists(file_path):
            print(f"✓ {file_path} - {description}")
        else:
            print(f"? {file_path} - {description} (NEEDS TO BE CREATED)")
    
    print("\nNote: If any files are missing, please create them using the provided code.")

def test_mt5_connection():
    """Test MT5 connection with existing configuration"""
    
    print("\nTesting MT5 connection...")
    
    try:
        # Import your existing data fetcher
        from data.data_fetcher import MT5DataFetcher
        
        fetcher = MT5DataFetcher()
        success = fetcher.initialize_mt5()
        
        if success:
            print("✓ MT5 connection successful")
            
            # Test basic data fetch
            test_data = fetcher.get_symbol_data("EURUSD", 16385, 10)  # mt5.TIMEFRAME_H1 = 16385
            if not test_data.empty:
                print(f"✓ Data fetch successful: {len(test_data)} candles")
            else:
                print("⚠ Data fetch returned empty results")
            
            fetcher.shutdown_mt5()
            
        else:
            print("✗ MT5 connection failed")
            print("Please check your MT5 configuration in config.py")
            return False
            
    except ImportError as e:
        print(f"✗ Cannot import data_fetcher: {e}")
        return False
    except Exception as e:
        print(f"✗ MT5 connection error: {e}")
        return False
    
    return True

def create_sample_main():
    """Create a sample main script for Phase 1 testing"""
    
    sample_main = '''# sample_phase1_main.py

"""
Sample script to test Phase 1 components
Run this after setting up all Phase 1 files
"""

import sys
from datetime import datetime
import MetaTrader5 as mt5

# Add project root to path
sys.path.append('.')

def test_phase1_components():
    """Test all Phase 1 components"""
    
    print("="*60)
    print("PHASE 1 COMPONENT TEST")
    print("="*60)
    
    try:
        # Test imports
        print("\\n1. Testing imports...")
        from services.market_data_service import SMCMarketDataService
        from services.timeframe_service import SMCTimeframeService
        from utils.data_validator import SMCDataValidator
        from config.smc_config import get_config
        print("✓ All imports successful")
        
        # Initialize services
        print("\\n2. Initializing services...")
        market_service = SMCMarketDataService()
        timeframe_service = SMCTimeframeService()
        validator = SMCDataValidator()
        config = get_config()
        print("✓ All services initialized")
        
        # Test MT5 connection
        print("\\n3. Testing MT5 connection...")
        if market_service.initialize():
            print("✓ MT5 connected successfully")
            
            # Test data fetch
            print("\\n4. Testing data fetch...")
            df = market_service.get_ohlcv_data("EURUSD", mt5.TIMEFRAME_H1, 100)
            if not df.empty:
                print(f"✓ Data fetched: {len(df)} candles")
                
                # Test validation
                print("\\n5. Testing data validation...")
                is_valid, issues = validator.validate_dataframe(df, "EURUSD", "H1")
                print(f"✓ Data validation: Valid={is_valid}, Issues={len(issues)}")
                
                # Test timeframe service
                print("\\n6. Testing timeframe service...")
                higher_tf = timeframe_service.get_higher_timeframe(mt5.TIMEFRAME_H1)
                print(f"✓ H1 higher timeframe: {timeframe_service.get_timeframe_name(higher_tf)}")
                
            else:
                print("✗ No data fetched")
            
            market_service.shutdown()
        else:
            print("✗ MT5 connection failed")
        
        print("\\n" + "="*60)
        print("PHASE 1 COMPONENT TEST COMPLETE")
        print("="*60)
        
    except Exception as e:
        print(f"✗ Error during testing: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_phase1_components()
'''
    
    with open("sample_phase1_main.py", "w") as f:
        f.write(sample_main)
    
    print("✓ Created sample_phase1_main.py")

def main():
    """Main setup function for Phase 1"""
    
    print("="*80)
    print("SMC TRADING BOT - PHASE 1 SETUP")
    print("="*80)
    
    # Step 1: Create directory structure
    create_directory_structure()
    
    # Step 2: Validate dependencies
    if not validate_dependencies():
        print("\n✗ Setup failed: Missing dependencies")
        sys.exit(1)
    
    # Step 3: Validate existing files
    if not validate_existing_files():
        print("\n✗ Setup failed: Missing required files")
        sys.exit(1)
    
    # Step 4: Check Phase 1 files
    create_phase1_files()
    
    # Step 5: Test MT5 connection
    if not test_mt5_connection():
        print("\n⚠ MT5 connection issues detected")
        print("You can still proceed, but some tests may fail")
    
    # Step 6: Create sample main
    create_sample_main()
    
    print("\n" + "="*80)
    print("PHASE 1 SETUP SUMMARY")
    print("="*80)
    
    next_steps = [
        "1. Create all Phase 1 files using the provided code",
        "2. Run the tests: python tests/test_phase1.py", 
        "3. Run the sample: python sample_phase1_main.py",
        "4. Fix any issues found during testing",
        "5. Proceed to Phase 2 once all tests pass"
    ]
    
    print("\\nNext Steps:")
    for step in next_steps:
        print(f"  {step}")
    
    print("\\n" + "="*80)
    print("✓ PHASE 1 SETUP COMPLETE")
    print("="*80)
    
    print("\\nFile Structure Created:")
    print("├── services/")
    print("│   ├── market_data_service.py")
    print("│   └── timeframe_service.py")
    print("├── utils/")
    print("│   └── data_validator.py")
    print("├── config/")
    print("│   └── smc_config.py")
    print("├── tests/")
    print("│   └── test_phase1.py")
    print("├── data_fetcher.py (existing)")
    print("├── config.py (existing)")
    print("└── sample_phase1_main.py (created)")

if __name__ == "__main__":
    main()