"""
RBI Trader - Hyperliquid Data Fetcher
Pulls candle data directly from Hyperliquid DEX (no API key needed for public data)
"""
import sys
import os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import pandas as pd
from datetime import datetime, timedelta
from hyperliquid.info import Info

# Hyperliquid supported intervals
HL_INTERVALS = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"]

def fetch_hl_candles(coin="BTC", interval="1h", lookback_days=180):
    """
    Fetch OHLCV candles from Hyperliquid.
    
    Args:
        coin: Trading pair (e.g., "BTC", "ETH", "SOL")
        interval: Candle interval (1m, 5m, 15m, 1h, 4h, 6h, 1d, etc.)
        lookback_days: How many days of history
    
    Returns:
        pandas DataFrame with Open, High, Low, Close, Volume columns
    """
    if interval not in HL_INTERVALS:
        print(f"Invalid interval '{interval}'. Valid: {HL_INTERVALS}")
        return None
    
    info = Info(base_url="https://api.hyperliquid.xyz", skip_ws=True)
    
    end_time = int(datetime.now().timestamp() * 1000)
    start_time = int((datetime.now() - timedelta(days=lookback_days)).timestamp() * 1000)
    
    print(f"Fetching {coin} {interval} candles ({lookback_days} days)...")
    
    # Hyperliquid may limit results per request, so we paginate
    all_candles = []
    current_start = start_time
    
    while current_start < end_time:
        candles = info.candles_snapshot(coin, interval, current_start, end_time)
        
        if not candles:
            break
        
        all_candles.extend(candles)
        
        # Move start to after last candle
        last_time = candles[-1]["t"]
        if last_time <= current_start:
            break
        current_start = last_time + 1
        
        # If we got fewer candles than expected, we've reached the end
        if len(candles) < 500:
            break
    
    if not all_candles:
        print("No candle data returned")
        return None
    
    # Remove duplicates by timestamp
    seen = set()
    unique_candles = []
    for c in all_candles:
        if c["t"] not in seen:
            seen.add(c["t"])
            unique_candles.append(c)
    
    df = pd.DataFrame({
        "Open": [float(c["o"]) for c in unique_candles],
        "High": [float(c["h"]) for c in unique_candles],
        "Low": [float(c["l"]) for c in unique_candles],
        "Close": [float(c["c"]) for c in unique_candles],
        "Volume": [float(c["v"]) for c in unique_candles],
    }, index=pd.to_datetime([c["t"] for c in unique_candles], unit="ms"))
    
    df.index.name = "Date"
    df.sort_index(inplace=True)
    df.dropna(inplace=True)
    
    print(f"Got {len(df)} candles ({df.index[0]} to {df.index[-1]})")
    return df


def list_hl_coins():
    """List available trading pairs on Hyperliquid."""
    info = Info(base_url="https://api.hyperliquid.xyz", skip_ws=True)
    meta = info.meta()
    coins = [asset["name"] for asset in meta["universe"]]
    return sorted(coins)


if __name__ == "__main__":
    # Quick test
    df = fetch_hl_candles("BTC", "1h", lookback_days=7)
    if df is not None:
        print(f"\n{df.tail(10)}")
        print(f"\nAvailable coins (first 20): {list_hl_coins()[:20]}")
