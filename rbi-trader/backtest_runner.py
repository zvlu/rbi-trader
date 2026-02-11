"""
RBI Trader - Backtest Runner
Main entry point: fetch data, run strategies, show results
"""
import sys
import os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import pandas as pd
from backtesting import Backtest
from strategies import STRATEGIES
from config import ACCOUNT_SIZE, COMMISSION, MARGIN

def get_data(source, coin, interval, lookback_days):
    """Fetch data from selected source."""
    if source == "hl":
        from hl_data import fetch_hl_candles
        return fetch_hl_candles(coin, interval, lookback_days)
    else:
        from data_fetcher import fetch_btc_data
        return fetch_btc_data(interval, lookback_days)

def run_backtest(strategy_name="rsi_mean_reversion", interval="1h", lookback_days=180, show_plot=True, source="hl", coin="BTC"):
    """Run a single strategy backtest."""
    
    if strategy_name not in STRATEGIES:
        print(f"Unknown strategy: {strategy_name}")
        print(f"Available: {list(STRATEGIES.keys())}")
        return None
    
    print(f"\n{'='*60}")
    print(f"  RBI TRADER - Backtest")
    print(f"  Strategy: {strategy_name}")
    print(f"  Interval: {interval} | Lookback: {lookback_days} days")
    print(f"  Account: ${ACCOUNT_SIZE:,.0f} | Commission: {COMMISSION*100}%")
    print(f"{'='*60}\n")
    
    # Fetch data
    print(f"Fetching {coin} data from {source}...")
    df = get_data(source, coin, interval, lookback_days)
    print(f"   Got {len(df)} candles ({df.index[0].date()} to {df.index[-1].date()})")
    
    # Run backtest
    strategy_class = STRATEGIES[strategy_name]
    bt = Backtest(
        df,
        strategy_class,
        cash=ACCOUNT_SIZE,
        commission=COMMISSION,
        margin=MARGIN,
        exclusive_orders=True,
        trade_on_close=True,
    )
    
    print("🔄 Running backtest...")
    results = bt.run()
    
    # Print results
    print(f"\n{'='*60}")
    print(f"  RESULTS")
    print(f"{'='*60}")
    
    key_metrics = [
        ("Return [%]", f"{results['Return [%]']:.2f}%"),
        ("Buy & Hold Return [%]", f"{results['Buy & Hold Return [%]']:.2f}%"),
        ("Max Drawdown [%]", f"{results['Max. Drawdown [%]']:.2f}%"),
        ("# Trades", f"{results['# Trades']}"),
        ("Win Rate [%]", f"{results['Win Rate [%]']:.1f}%"),
        ("Profit Factor", f"{results.get('Profit Factor', 'N/A')}"),
        ("Sharpe Ratio", f"{results['Sharpe Ratio']:.3f}" if pd.notna(results['Sharpe Ratio']) else "N/A"),
        ("Avg Trade [%]", f"{results['Avg. Trade [%]']:.2f}%"),
        ("Max Trade Duration", f"{results['Max. Trade Duration']}"),
        ("Equity Final [$]", f"${results['Equity Final [$]']:,.2f}"),
    ]
    
    for label, value in key_metrics:
        print(f"  {label:<28} {value}")
    
    print(f"{'='*60}\n")
    
    # Show interactive chart
    if show_plot:
        print("📈 Opening interactive chart...")
        bt.plot(open_browser=True)
    
    return results

def compare_strategies(interval="1h", lookback_days=180, source="hl", coin="BTC"):
    """Run all strategies and compare results."""
    
    print(f"\n{'='*60}")
    print(f"  RBI TRADER - Strategy Comparison")
    print(f"  Interval: {interval} | Lookback: {lookback_days} days")
    print(f"{'='*60}\n")
    
    print(f"Fetching {coin} data from {source}...")
    df = get_data(source, coin, interval, lookback_days)
    if df is None or df.empty:
        print("Failed to fetch data")
        return []
    print(f"   Got {len(df)} candles\n")
    
    results_table = []
    
    for name, strategy_class in STRATEGIES.items():
        try:
            bt = Backtest(
                df,
                strategy_class,
                cash=ACCOUNT_SIZE,
                commission=COMMISSION,
                margin=MARGIN,
                exclusive_orders=True,
                trade_on_close=True,
            )
            r = bt.run()
            results_table.append({
                "Strategy": name,
                "Return %": round(r["Return [%]"], 2),
                "Max DD %": round(r["Max. Drawdown [%]"], 2),
                "Trades": r["# Trades"],
                "Win Rate %": round(r["Win Rate [%]"], 1),
                "Sharpe": round(r["Sharpe Ratio"], 3) if pd.notna(r["Sharpe Ratio"]) else None,
                "Final $": round(r["Equity Final [$]"], 2),
            })
            print(f"  ✅ {name}")
        except Exception as e:
            print(f"  ❌ {name}: {e}")
    
    if results_table:
        comparison = pd.DataFrame(results_table)
        comparison = comparison.sort_values("Return %", ascending=False)
        print(f"\n{'='*60}")
        print(comparison.to_string(index=False))
        print(f"{'='*60}")
        print(f"\n  Buy & Hold baseline: run individual strategy for comparison")
    
    return results_table

if __name__ == "__main__":
    args = sys.argv[1:]
    
    if len(args) == 0 or args[0] == "compare":
        interval = args[1] if len(args) > 1 else "1h"
        days = int(args[2]) if len(args) > 2 else 180
        compare_strategies(interval, days)
    else:
        strategy = args[0]
        interval = args[1] if len(args) > 1 else "1h"
        days = int(args[2]) if len(args) > 2 else 180
        plot = "--no-plot" not in args
        run_backtest(strategy, interval, days, show_plot=plot)
