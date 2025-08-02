# config.py

import MetaTrader5 as mt5

# --- MT5 Account Credentials ---
MT5_LOGIN = 94003752
MT5_PASSWORD = "-lXiNv6j"
MT5_SERVER = "MetaQuotes-Demo"
# ==========================================

# MT5_LOGIN = 52435772
# MT5_PASSWORD = "@Bh!fBB6K$RAPz"
# MT5_SERVER = "ICMarketsSC-Demo"

# ==========================================

# MT5_LOGIN = 222703085
# MT5_PASSWORD = "Akunne667#"
# MT5_SERVER = "Exness-MT5Real30"

# --- Data Fetching Parameters ---
LOOKBACK_PERIOD = 2000  # Number of candles to fetch for analysis
PRIMARY_TIMEFRAME = mt5.TIMEFRAME_H1 # Main timeframe for your analysis (e.g., H1 for hourly)
HIGHER_TIMEFRAMES = [mt5.TIMEFRAME_H4, mt5.TIMEFRAME_D1] # Higher timeframes for context (if needed, though not directly used in the provided trendline logic)

# --- Trading Symbols ---
TRADING_SYMBOLS = [
    "AUDCAD", "AUDCHF", "AUDHKD", "AUDJPY", "AUDNZD", "AUDSGD", "AUDUSD",
    "CADHKD", "CADJPY", "CADSGD",
    "CHFHKD", "CHFJPY", "CHFZAR",
    "EURAUD", "EURCAD", "EURCHF", "EURCZK", "EURGBP", "EURHKD",
    "EURHUF", "EURJPY", "EURNOK", "EURNZD", "EURPLN", "EURSEK", "EURSGD",
    "EURTRY", "EURUSD",
    "GBPAUD", "GBPCAD", "GBPCHF", "GBPJPY", "GBPNZD", "GBPSGD", "GBPUSD",
    "HKDJPY",
    "NZDCAD", "NZDCHF", "NZDJPY", "NZDSGD", "NZDUSD",
    "SGDCAD", "SGDCHF", "SGDJPY",
    "USDCAD", "USDCHF", "USDHKD", "USDJPY", "USDSGD", "USDZAR",
    "ZARJPY"
]