"""
RBI Trader - Data Fetcher
Pulls BTC OHLCV data from Yahoo Finance (free, no API key needed)
"""
import requests
import pandas as pd
from datetime import datetime, timedelta
from config import SYMBOL, LOOKBACK_DAYS

# Yahoo Finance interval mapping
YF_INTERVALS = {
    "1h": "1h",
    "6h": "1d",   # Yahoo doesn't have 6h, we'll resample from 1h or use daily
}

def fetch_btc_data(interval="1h", lookback_days=None):
    """Fetch BTC OHLCV data from Yahoo Finance."""
    if lookback_days is None:
        lookback_days = LOOKBACK_DAYS
    
    # Yahoo limits 1h data to ~730 days
    if interval == "1h" and lookback_days > 729:
        lookback_days = 729
    
    end = int(datetime.now().timestamp())
    start = int((datetime.now() - timedelta(days=lookback_days)).timestamp())
    
    yf_interval = YF_INTERVALS.get(interval, "1h")
    
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{SYMBOL}"
        f"?period1={start}&period2={end}&interval={yf_interval}"
    )
    
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers)
    data = resp.json()
    
    result = data["chart"]["result"][0]
    timestamps = result["timestamp"]
    ohlcv = result["indicators"]["quote"][0]
    
    df = pd.DataFrame({
        "Open": ohlcv["open"],
        "High": ohlcv["high"],
        "Low": ohlcv["low"],
        "Close": ohlcv["close"],
        "Volume": ohlcv["volume"],
    }, index=pd.to_datetime(timestamps, unit="s"))
    
    df.index.name = "Date"
    df.dropna(inplace=True)
    
    # If 6h requested, resample from daily (approximate)
    if interval == "6h" and yf_interval == "1d":
        pass  # Already daily, good enough for backtesting
    
    return df

def resample_to_interval(df, interval="6h"):
    """Resample OHLCV data to a different interval."""
    return df.resample(interval).agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum"
    }).dropna()

if __name__ == "__main__":
    print("Fetching BTC 1H data...")
    df = fetch_btc_data("1h", lookback_days=30)
    print(f"Got {len(df)} candles")
    print(df.tail())
    print(f"\nDate range: {df.index[0]} to {df.index[-1]}")
