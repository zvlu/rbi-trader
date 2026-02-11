"""
RBI Trader - Parameter Optimizer
Uses backtesting.py's built-in optimize() method
"""
import sys, os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import pandas as pd
from backtesting import Backtest
from strategies import STRATEGIES
from config import ACCOUNT_SIZE, COMMISSION, MARGIN

# Parameter ranges for each strategy
PARAM_RANGES = {
    "rsi_mean_reversion": dict(
        rsi_length=range(10, 21, 2),
        rsi_oversold=range(20, 40, 5),
        rsi_overbought=range(65, 85, 5),
        ema_filter=range(30, 70, 10),
    ),
    "ema_crossover": dict(
        fast_ema=range(5, 15, 2),
        slow_ema=range(15, 35, 5),
    ),
    "macd_momentum": dict(
        fast=range(8, 16, 2),
        slow=range(20, 32, 3),
        signal=range(7, 13, 2),
        ema_trend=range(80, 140, 20),
    ),
    "bb_squeeze": dict(
        bb_length=range(15, 30, 5),
        bb_std=[1.5, 2.0, 2.5, 3.0],
        rsi_length=range(10, 20, 2),
    ),
    "supertrend": dict(
        st_length=range(7, 21, 2),
        st_multiplier=[2.0, 2.5, 3.0, 3.5, 4.0],
    ),
    "ichimoku_cloud": dict(
        tenkan=range(7, 13, 2),
        kijun=range(22, 32, 3),
    ),
    "vwap_volume": dict(
        vwap_length=range(14, 28, 2),
        vol_mult=[1.2, 1.5, 1.8, 2.0],
    ),
}

def optimize_strategy(strategy_name, df, maximize="Return [%]"):
    """Optimize a strategy's parameters on given data."""
    if strategy_name not in STRATEGIES:
        return {"error": f"Unknown strategy: {strategy_name}"}

    strategy_class = STRATEGIES[strategy_name]
    params = PARAM_RANGES.get(strategy_name, {})

    if not params:
        return {"error": f"No parameter ranges defined for {strategy_name}"}

    bt = Backtest(
        df, strategy_class,
        cash=ACCOUNT_SIZE, commission=COMMISSION,
        margin=MARGIN, exclusive_orders=True, trade_on_close=True,
    )

    try:
        stats = bt.optimize(
            **params,
            maximize=maximize,
            max_tries=200,
            return_heatmap=False,
        )
    except Exception as e:
        return {"error": str(e)}

    # Extract best params
    best_params = {}
    for key in params:
        val = getattr(stats._strategy, key, None)
        if val is not None:
            best_params[key] = val if not hasattr(val, 'item') else val.item()

    return {
        "strategy": strategy_name,
        "best_params": best_params,
        "return_pct": round(float(stats["Return [%]"]), 2),
        "max_drawdown_pct": round(float(stats["Max. Drawdown [%]"]), 2),
        "trades": int(stats["# Trades"]),
        "win_rate_pct": round(float(stats["Win Rate [%]"]), 1),
        "sharpe": round(float(stats["Sharpe Ratio"]), 3) if pd.notna(stats["Sharpe Ratio"]) else None,
        "equity_final": round(float(stats["Equity Final [$]"]), 2),
    }
