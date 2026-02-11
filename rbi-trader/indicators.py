"""
RBI Trader - Indicator Engine
Wraps pandas-ta for easy indicator generation
"""
import pandas_ta as ta

def add_indicators(df, strategy="default"):
    """Add technical indicators to OHLCV dataframe."""
    strategies = {
        "default": _default_indicators,
        "momentum": _momentum_indicators,
        "trend": _trend_indicators,
        "volatility": _volatility_indicators,
        "full": _full_indicators,
    }
    
    func = strategies.get(strategy, _default_indicators)
    return func(df.copy())

def _default_indicators(df):
    """Core indicators for most strategies."""
    df["RSI_14"] = ta.rsi(df["Close"], length=14)
    df["EMA_9"] = ta.ema(df["Close"], length=9)
    df["EMA_21"] = ta.ema(df["Close"], length=21)
    df["EMA_50"] = ta.ema(df["Close"], length=50)
    
    macd = ta.macd(df["Close"])
    if macd is not None:
        df = df.join(macd)
    
    bb = ta.bbands(df["Close"], length=20)
    if bb is not None:
        df = df.join(bb)
    
    df["ATR_14"] = ta.atr(df["High"], df["Low"], df["Close"], length=14)
    df["Volume_SMA_20"] = ta.sma(df["Volume"], length=20)
    
    return df

def _momentum_indicators(df):
    """Momentum-focused indicators."""
    df["RSI_14"] = ta.rsi(df["Close"], length=14)
    df["RSI_7"] = ta.rsi(df["Close"], length=7)
    
    macd = ta.macd(df["Close"])
    if macd is not None:
        df = df.join(macd)
    
    stoch = ta.stoch(df["High"], df["Low"], df["Close"])
    if stoch is not None:
        df = df.join(stoch)
    
    df["MOM_10"] = ta.mom(df["Close"], length=10)
    df["ROC_10"] = ta.roc(df["Close"], length=10)
    
    return df

def _trend_indicators(df):
    """Trend-following indicators."""
    for length in [9, 21, 50, 100, 200]:
        df[f"EMA_{length}"] = ta.ema(df["Close"], length=length)
        df[f"SMA_{length}"] = ta.sma(df["Close"], length=length)
    
    adx = ta.adx(df["High"], df["Low"], df["Close"])
    if adx is not None:
        df = df.join(adx)
    
    df["ATR_14"] = ta.atr(df["High"], df["Low"], df["Close"], length=14)
    
    supertrend = ta.supertrend(df["High"], df["Low"], df["Close"])
    if supertrend is not None:
        df = df.join(supertrend)
    
    return df

def _volatility_indicators(df):
    """Volatility-focused indicators."""
    bb = ta.bbands(df["Close"], length=20)
    if bb is not None:
        df = df.join(bb)
    
    df["ATR_14"] = ta.atr(df["High"], df["Low"], df["Close"], length=14)
    df["ATR_7"] = ta.atr(df["High"], df["Low"], df["Close"], length=7)
    
    kc = ta.kc(df["High"], df["Low"], df["Close"])
    if kc is not None:
        df = df.join(kc)
    
    return df

def _full_indicators(df):
    """Kitchen sink - all indicator groups."""
    df = _default_indicators(df)
    df = _momentum_indicators(df)
    df = _trend_indicators(df)
    df = _volatility_indicators(df)
    return df

if __name__ == "__main__":
    from data_fetcher import fetch_btc_data
    
    df = fetch_btc_data("1h", lookback_days=30)
    df = add_indicators(df, "default")
    print(f"Columns: {list(df.columns)}")
    print(f"\n{df.tail()}")
