"""
RBI Trader - Hyperliquid Live Trader
Connects backtested strategies to Hyperliquid for paper/live trading.

IMPORTANT: 
- Use TESTNET first (api.hyperliquid-testnet.xyz)
- Never risk more than you can afford to lose
- Backtests != future performance
"""
import sys
import os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import time
from datetime import datetime
from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
import eth_account

# ============================================================
# CONFIG
# ============================================================
TESTNET = True  # ALWAYS start on testnet!
BASE_URL = constants.TESTNET_API_URL if TESTNET else constants.MAINNET_API_URL

def load_wallet(key_file="wallet_key.json"):
    """Load wallet from key file. Create template if missing."""
    if not os.path.exists(key_file):
        template = {
            "private_key": "YOUR_PRIVATE_KEY_HERE",
            "note": "Use a DEDICATED wallet for trading. Never use your main wallet.",
            "testnet": True
        }
        with open(key_file, "w") as f:
            json.dump(template, f, indent=2)
        print(f"Created {key_file} template. Add your private key and run again.")
        print("For testnet: get test funds at https://app.hyperliquid-testnet.xyz")
        return None, None
    
    with open(key_file) as f:
        config = json.load(f)
    
    if config["private_key"] == "YOUR_PRIVATE_KEY_HERE":
        print(f"Edit {key_file} with your private key first.")
        return None, None
    
    account = eth_account.Account.from_key(config["private_key"])
    return account, config


def get_account_info(address):
    """Get account balance and positions."""
    info = Info(BASE_URL, skip_ws=True)
    state = info.user_state(address)
    return state


def get_current_price(coin="BTC"):
    """Get current mid price for a coin."""
    info = Info(BASE_URL, skip_ws=True)
    mids = info.all_mids()
    return float(mids.get(coin, 0))


def place_market_order(exchange, coin, is_buy, size, reduce_only=False):
    """Place a market order on Hyperliquid."""
    order = exchange.market_open(
        coin,
        is_buy,
        size,
        None,  # No slippage override
        {"limit": {"tif": "Ioc"}}  # Immediate-or-cancel
    )
    return order


def place_limit_order(exchange, coin, is_buy, size, price, reduce_only=False):
    """Place a limit order."""
    order = exchange.order(
        coin,
        is_buy,
        size,
        price,
        {"limit": {"tif": "Gtc"}},  # Good-til-cancelled
        reduce_only=reduce_only,
    )
    return order


class LiveStrategyRunner:
    """
    Run a strategy live against Hyperliquid.
    Monitors signals and executes trades.
    """
    
    def __init__(self, coin="BTC", interval="1h", strategy_name="rsi_mean_reversion"):
        self.coin = coin
        self.interval = interval
        self.strategy_name = strategy_name
        self.info = Info(BASE_URL, skip_ws=True)
        self.running = False
        
    def check_signal(self):
        """Fetch latest candles and check for entry/exit signals."""
        from hl_data import fetch_hl_candles
        from indicators import add_indicators
        
        df = fetch_hl_candles(self.coin, self.interval, lookback_days=30)
        df = add_indicators(df, "default")
        
        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        signal = {
            "time": str(df.index[-1]),
            "price": latest["Close"],
            "rsi": latest.get("RSI_14"),
            "ema_9": latest.get("EMA_9"),
            "ema_21": latest.get("EMA_21"),
            "action": "hold",
        }
        
        # Simple signal logic (matches RSI_MeanReversion strategy)
        if self.strategy_name == "rsi_mean_reversion":
            if latest.get("RSI_14") and latest["RSI_14"] < 30 and latest["Close"] > latest.get("EMA_50", 0):
                signal["action"] = "buy"
            elif latest.get("RSI_14") and latest["RSI_14"] > 70:
                signal["action"] = "sell"
        
        elif self.strategy_name == "ema_crossover":
            if prev.get("EMA_9") and latest["EMA_9"] > latest["EMA_21"] and prev["EMA_9"] <= prev["EMA_21"]:
                signal["action"] = "buy"
            elif prev.get("EMA_9") and latest["EMA_9"] < latest["EMA_21"] and prev["EMA_9"] >= prev["EMA_21"]:
                signal["action"] = "sell"
        
        return signal
    
    def run_once(self):
        """Check signal once and return recommendation (no execution)."""
        signal = self.check_signal()
        
        net = "TESTNET" if TESTNET else "MAINNET"
        print(f"\n[{net}] {self.coin} Signal Check @ {signal['time']}")
        print(f"  Price: ${signal['price']:,.2f}")
        print(f"  RSI: {signal['rsi']:.1f}" if signal['rsi'] else "  RSI: N/A")
        print(f"  Signal: {signal['action'].upper()}")
        
        return signal


# ============================================================
# CLI
# ============================================================
if __name__ == "__main__":
    args = sys.argv[1:]
    
    if not args or args[0] == "signal":
        coin = args[1] if len(args) > 1 else "BTC"
        strategy = args[2] if len(args) > 2 else "rsi_mean_reversion"
        runner = LiveStrategyRunner(coin=coin, strategy_name=strategy)
        runner.run_once()
    
    elif args[0] == "price":
        coin = args[1] if len(args) > 1 else "BTC"
        price = get_current_price(coin)
        print(f"{coin}: ${price:,.2f}")
    
    elif args[0] == "coins":
        from hl_data import list_hl_coins
        coins = list_hl_coins()
        print(f"Available coins ({len(coins)}):")
        for i in range(0, len(coins), 10):
            print("  " + ", ".join(coins[i:i+10]))
    
    elif args[0] == "account":
        account, config = load_wallet()
        if account:
            state = get_account_info(account.address)
            print(json.dumps(state, indent=2))
    
    else:
        print("Usage:")
        print("  python hl_trader.py signal [coin] [strategy]  - Check current signal")
        print("  python hl_trader.py price [coin]              - Get current price")
        print("  python hl_trader.py coins                     - List available coins")
        print("  python hl_trader.py account                   - Show account info")
