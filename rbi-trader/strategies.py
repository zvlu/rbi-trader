"""
RBI Trader - Strategy Library
Pine Script patterns converted to Python for backtesting.py
"""
import numpy as np
import pandas as pd
from backtesting import Strategy
from backtesting.lib import crossover
import pandas_ta as ta

def _ind(series, close, **kwargs):
    """Wrapper to ensure indicator returns numpy array."""
    result = series(pd.Series(close), **kwargs)
    if result is None:
        return np.full(len(close), np.nan)
    return result.values

def _ema(close, length):
    r = ta.ema(pd.Series(close), length=length)
    return r.values if r is not None else np.full(len(close), np.nan)

def _rsi(close, length):
    r = ta.rsi(pd.Series(close), length=length)
    return r.values if r is not None else np.full(len(close), np.nan)

def _sma(data, length):
    r = ta.sma(pd.Series(data), length=length)
    return r.values if r is not None else np.full(len(data), np.nan)

# ============================================================
# STRATEGY 1: RSI Mean Reversion
# ============================================================
class RSI_MeanReversion(Strategy):
    rsi_length = 14
    rsi_oversold = 30
    rsi_overbought = 70
    ema_filter = 50
    sl_pct = 0.02
    tp_pct = 0.04

    def init(self):
        self.rsi = self.I(_rsi, self.data.Close, self.rsi_length, name="RSI")
        self.ema = self.I(_ema, self.data.Close, self.ema_filter, name="EMA")

    def next(self):
        if self.rsi[-1] < self.rsi_oversold and self.data.Close[-1] > self.ema[-1]:
            sl = self.data.Close[-1] * (1 - self.sl_pct)
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        elif self.rsi[-1] > self.rsi_overbought:
            self.position.close()


# ============================================================
# STRATEGY 2: EMA Crossover
# ============================================================
class EMA_Crossover(Strategy):
    fast_ema = 9
    slow_ema = 21
    sl_pct = 0.02
    tp_pct = 0.04

    def init(self):
        self.fast = self.I(_ema, self.data.Close, self.fast_ema, name="EMA_fast")
        self.slow = self.I(_ema, self.data.Close, self.slow_ema, name="EMA_slow")
        self.vol_sma = self.I(_sma, self.data.Volume, 20, name="Vol_SMA")

    def next(self):
        if crossover(self.fast, self.slow):
            if self.data.Volume[-1] > self.vol_sma[-1]:
                sl = self.data.Close[-1] * (1 - self.sl_pct)
                tp = self.data.Close[-1] * (1 + self.tp_pct)
                self.buy(sl=sl, tp=tp)
        elif crossover(self.slow, self.fast):
            self.position.close()


# ============================================================
# STRATEGY 3: MACD Momentum
# ============================================================
class MACD_Momentum(Strategy):
    fast = 12
    slow = 26
    signal = 9
    ema_trend = 100
    sl_pct = 0.025
    tp_pct = 0.05

    def init(self):
        close = pd.Series(self.data.Close)
        self.ema = self.I(_ema, self.data.Close, self.ema_trend, name="EMA_trend")
        
        macd_df = ta.macd(close, fast=self.fast, slow=self.slow, signal=self.signal)
        if macd_df is not None:
            self.macd_line = self.I(lambda: macd_df.iloc[:, 0].values, name="MACD")
            self.macd_signal = self.I(lambda: macd_df.iloc[:, 1].values, name="Signal")
        else:
            n = len(self.data.Close)
            self.macd_line = self.I(lambda: np.full(n, np.nan), name="MACD")
            self.macd_signal = self.I(lambda: np.full(n, np.nan), name="Signal")

    def next(self):
        if (crossover(self.macd_line, self.macd_signal) and 
            self.data.Close[-1] > self.ema[-1]):
            sl = self.data.Close[-1] * (1 - self.sl_pct)
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        elif crossover(self.macd_signal, self.macd_line):
            self.position.close()


# ============================================================
# STRATEGY 4: Bollinger Band Squeeze
# ============================================================
class BB_Squeeze(Strategy):
    bb_length = 20
    bb_std = 2.0
    rsi_length = 14
    sl_pct = 0.02
    tp_pct = 0.06

    def init(self):
        close = pd.Series(self.data.Close)
        self.rsi = self.I(_rsi, self.data.Close, self.rsi_length, name="RSI")
        
        bb = ta.bbands(close, length=self.bb_length, std=self.bb_std)
        if bb is not None:
            self.bb_lower = self.I(lambda: bb.iloc[:, 0].values, name="BB_lower")
            self.bb_mid = self.I(lambda: bb.iloc[:, 1].values, name="BB_mid")
            self.bb_upper = self.I(lambda: bb.iloc[:, 2].values, name="BB_upper")
        else:
            n = len(self.data.Close)
            self.bb_lower = self.I(lambda: np.full(n, np.nan), name="BB_lower")
            self.bb_mid = self.I(lambda: np.full(n, np.nan), name="BB_mid")
            self.bb_upper = self.I(lambda: np.full(n, np.nan), name="BB_upper")

    def next(self):
        if (self.data.Close[-1] > self.bb_upper[-1] and 
            self.rsi[-1] > 50 and self.rsi[-1] < 80):
            sl = self.bb_mid[-1]
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        elif self.data.Close[-1] < self.bb_lower[-1]:
            self.position.close()


# ============================================================
# STRATEGY 5: Supertrend
# ============================================================
class Supertrend_Strategy(Strategy):
    st_length = 10
    st_multiplier = 3.0
    sl_pct = 0.025
    tp_pct = 0.05

    def init(self):
        close = pd.Series(self.data.Close)
        high = pd.Series(self.data.High)
        low = pd.Series(self.data.Low)
        st = ta.supertrend(high, low, close, length=self.st_length, multiplier=self.st_multiplier)
        if st is not None:
            # columns: SUPERT_len_mult, SUPERTd_len_mult, SUPERTl_len_mult, SUPERTs_len_mult
            self.st_direction = self.I(lambda: st.iloc[:, 1].values, name="ST_dir")
            self.st_line = self.I(lambda: st.iloc[:, 0].values, name="ST_line")
        else:
            n = len(self.data.Close)
            self.st_direction = self.I(lambda: np.full(n, np.nan), name="ST_dir")
            self.st_line = self.I(lambda: np.full(n, np.nan), name="ST_line")

    def next(self):
        if len(self.st_direction) < 2:
            return
        # Direction flips from -1 to 1 = buy
        if self.st_direction[-1] == 1 and self.st_direction[-2] == -1:
            sl = self.data.Close[-1] * (1 - self.sl_pct)
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        # Direction flips from 1 to -1 = sell
        elif self.st_direction[-1] == -1 and self.st_direction[-2] == 1:
            self.position.close()


# ============================================================
# STRATEGY 6: Ichimoku Cloud
# ============================================================
class Ichimoku_Cloud(Strategy):
    tenkan = 9
    kijun = 26
    sl_pct = 0.03
    tp_pct = 0.06

    def init(self):
        high = pd.Series(self.data.High)
        low = pd.Series(self.data.Low)
        close = pd.Series(self.data.Close)
        ich = ta.ichimoku(high, low, close, tenkan=self.tenkan, kijun=self.kijun)
        if ich is not None and len(ich) == 2:
            ichi_df = ich[0]  # ichimoku returns (df, df) tuple
            cols = ichi_df.columns.tolist()
            # ISA (Senkou Span A), ISB (Senkou Span B), ITS (Tenkan), IKS (Kijun)
            self.tenkan_line = self.I(lambda: ichi_df.iloc[:, 0].values, name="Tenkan")
            self.kijun_line = self.I(lambda: ichi_df.iloc[:, 1].values, name="Kijun")
            self.span_a = self.I(lambda: ichi_df.iloc[:, 2].values, name="SpanA")
            self.span_b = self.I(lambda: ichi_df.iloc[:, 3].values, name="SpanB")
        else:
            n = len(self.data.Close)
            self.tenkan_line = self.I(lambda: np.full(n, np.nan), name="Tenkan")
            self.kijun_line = self.I(lambda: np.full(n, np.nan), name="Kijun")
            self.span_a = self.I(lambda: np.full(n, np.nan), name="SpanA")
            self.span_b = self.I(lambda: np.full(n, np.nan), name="SpanB")

    def next(self):
        # TK cross above cloud
        if (crossover(self.tenkan_line, self.kijun_line) and
            self.data.Close[-1] > max(self.span_a[-1], self.span_b[-1])):
            sl = self.data.Close[-1] * (1 - self.sl_pct)
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        elif crossover(self.kijun_line, self.tenkan_line):
            self.position.close()


# ============================================================
# STRATEGY 7: VWAP + Volume Profile
# ============================================================
class VWAP_Volume(Strategy):
    vwap_length = 20
    vol_mult = 1.5
    sl_pct = 0.02
    tp_pct = 0.04

    def init(self):
        close = pd.Series(self.data.Close)
        high = pd.Series(self.data.High)
        low = pd.Series(self.data.Low)
        volume = pd.Series(self.data.Volume)
        
        # Approximate VWAP as volume-weighted moving average of typical price
        typical = (high + low + close) / 3
        vwap = ta.sma(typical * volume, length=self.vwap_length) / ta.sma(volume, length=self.vwap_length)
        self.vwap = self.I(lambda: vwap.values if vwap is not None else np.full(len(close), np.nan), name="VWAP")
        self.vol_sma = self.I(_sma, self.data.Volume, 20, name="Vol_SMA")
        self.rsi = self.I(_rsi, self.data.Close, 14, name="RSI")

    def next(self):
        if np.isnan(self.vwap[-1]) or np.isnan(self.vol_sma[-1]):
            return
        # Buy: price crosses above VWAP with high volume
        if (self.data.Close[-1] > self.vwap[-1] and
            self.data.Close[-2] <= self.vwap[-2] and
            self.data.Volume[-1] > self.vol_sma[-1] * self.vol_mult and
            self.rsi[-1] > 40 and self.rsi[-1] < 70):
            sl = self.data.Close[-1] * (1 - self.sl_pct)
            tp = self.data.Close[-1] * (1 + self.tp_pct)
            self.buy(sl=sl, tp=tp)
        # Sell: price drops below VWAP
        elif self.data.Close[-1] < self.vwap[-1] and self.data.Close[-2] >= self.vwap[-2]:
            self.position.close()


# Registry
STRATEGIES = {
    "rsi_mean_reversion": RSI_MeanReversion,
    "ema_crossover": EMA_Crossover,
    "macd_momentum": MACD_Momentum,
    "bb_squeeze": BB_Squeeze,
    "supertrend": Supertrend_Strategy,
    "ichimoku_cloud": Ichimoku_Cloud,
    "vwap_volume": VWAP_Volume,
}
