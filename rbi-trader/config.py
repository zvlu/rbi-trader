# RBI Trader - Configuration
# ===========================

# Account settings (realistic BTC trading)
ACCOUNT_SIZE = 1_000_000     # Starting capital in USD (high for BTC price compatibility)
COMMISSION = 0.001           # 0.1% per trade (typical exchange fee)
MARGIN = 1.0                 # 1.0 = no leverage, 0.5 = 2x leverage

# Data settings
SYMBOL = "BTC-USD"
INTERVALS = ["1h", "6h"]
DEFAULT_INTERVAL = "1h"
LOOKBACK_DAYS = 365          # 1 year of data

# Backtest defaults
RISK_PER_TRADE = 0.02        # Risk 2% per trade
STOP_LOSS_PCT = 0.02         # 2% stop loss
TAKE_PROFIT_PCT = 0.04       # 4% take profit (2:1 R/R)
