"""
RBI Trader - FastAPI Backend
"""
import sys, os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import traceback
import pandas as pd
from pathlib import Path
from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional

from config import ACCOUNT_SIZE, COMMISSION, MARGIN
from strategies import STRATEGIES
from hl_data import fetch_hl_candles, list_hl_coins, HL_INTERVALS
from hl_trader import get_current_price, LiveStrategyRunner, get_account_info, load_wallet
from backtest_runner import run_backtest as _run_backtest, get_data
from optimizer import optimize_strategy, PARAM_RANGES
from tv_scraper import get_editors_picks

app = FastAPI(title="RBI Trader", version="1.0.0")

# Serve static files
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# In-memory wallet config (never persisted beyond this process for safety)
_wallet_config = {"private_key": None, "address": None}


# ── Price ────────────────────────────────────────────────────
@app.get("/api/price/{coin}")
async def price(coin: str = "BTC"):
    try:
        p = get_current_price(coin.upper())
        return {"coin": coin.upper(), "price": p}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── Candles ──────────────────────────────────────────────────
@app.get("/api/candles/{coin}/{interval}")
async def candles(coin: str, interval: str = "1h", days: int = Query(30, ge=1, le=730)):
    try:
        df = fetch_hl_candles(coin.upper(), interval, lookback_days=days)
        if df is None or df.empty:
            return JSONResponse({"error": "No data"}, 404)
        # Auto-detect decimals based on price magnitude
        sample_price = df["Close"].iloc[-1]
        decimals = 2 if sample_price > 1 else 6 if sample_price > 0.001 else 8
        records = []
        for ts, row in df.iterrows():
            records.append({
                "time": int(ts.timestamp()),
                "open": round(row["Open"], decimals),
                "high": round(row["High"], decimals),
                "low": round(row["Low"], decimals),
                "close": round(row["Close"], decimals),
                "volume": round(row["Volume"], 2),
            })
        return {"coin": coin.upper(), "interval": interval, "count": len(records), "candles": records}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── Signal ───────────────────────────────────────────────────
@app.get("/api/signal/{coin}/{strategy}")
async def signal(coin: str, strategy: str = "rsi_mean_reversion"):
    try:
        if strategy not in STRATEGIES:
            return JSONResponse({"error": f"Unknown strategy. Available: {list(STRATEGIES.keys())}"}, 400)
        runner = LiveStrategyRunner(coin=coin.upper(), strategy_name=strategy)
        sig = runner.check_signal()
        return sig
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── Backtest ─────────────────────────────────────────────────
@app.get("/api/backtest/{strategy}/{coin}/{interval}")
async def backtest(strategy: str, coin: str, interval: str, days: int = Query(180, ge=1, le=730)):
    try:
        if strategy not in STRATEGIES:
            return JSONResponse({"error": f"Unknown strategy"}, 400)

        from backtesting import Backtest
        df = get_data("hl", coin.upper(), interval, days)
        if df is None or df.empty:
            return JSONResponse({"error": "No data"}, 404)

        bt = Backtest(df, STRATEGIES[strategy], cash=ACCOUNT_SIZE, commission=COMMISSION,
                      margin=MARGIN, exclusive_orders=True, trade_on_close=True)
        r = bt.run()

        return {
            "strategy": strategy,
            "coin": coin.upper(),
            "interval": interval,
            "days": days,
            "return_pct": round(float(r["Return [%]"]), 2),
            "buy_hold_pct": round(float(r["Buy & Hold Return [%]"]), 2),
            "max_drawdown_pct": round(float(r["Max. Drawdown [%]"]), 2),
            "trades": int(r["# Trades"]),
            "win_rate_pct": round(float(r["Win Rate [%]"]), 1),
            "sharpe": round(float(r["Sharpe Ratio"]), 3) if pd.notna(r["Sharpe Ratio"]) else None,
            "profit_factor": round(float(r["Profit Factor"]), 2) if pd.notna(r.get("Profit Factor")) else None,
            "equity_final": round(float(r["Equity Final [$]"]), 2),
            "avg_trade_pct": round(float(r["Avg. Trade [%]"]), 2),
        }
    except Exception as e:
        traceback.print_exc()
        return JSONResponse({"error": str(e)}, 500)


# ── Optimize ─────────────────────────────────────────────────
@app.get("/api/optimize/{strategy}/{coin}/{interval}")
async def optimize(strategy: str, coin: str, interval: str, days: int = Query(180, ge=1, le=730)):
    try:
        df = get_data("hl", coin.upper(), interval, days)
        if df is None or df.empty:
            return JSONResponse({"error": "No data"}, 404)
        result = optimize_strategy(strategy, df)
        return result
    except Exception as e:
        traceback.print_exc()
        return JSONResponse({"error": str(e)}, 500)


# ── Strategies & Coins ───────────────────────────────────────
@app.get("/api/strategies")
async def strategies():
    return {"strategies": list(STRATEGIES.keys())}

@app.get("/api/coins")
async def coins():
    try:
        c = list_hl_coins()
        return {"coins": c}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── Wallet ───────────────────────────────────────────────────
class WalletConnect(BaseModel):
    private_key: str

@app.post("/api/wallet/connect")
async def wallet_connect(body: WalletConnect):
    try:
        import eth_account
        account = eth_account.Account.from_key(body.private_key)
        _wallet_config["private_key"] = body.private_key
        _wallet_config["address"] = account.address
        return {"address": account.address, "connected": True}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 400)

@app.get("/api/account")
async def account():
    if not _wallet_config["address"]:
        return {"connected": False}
    try:
        state = get_account_info(_wallet_config["address"])
        return {"connected": True, "address": _wallet_config["address"], "state": state}
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── TradingView Scraper ─────────────────────────────────────
@app.get("/api/tv/editors-picks")
async def tv_editors_picks(refresh: bool = False):
    try:
        return get_editors_picks(force_refresh=refresh)
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)


# ── Root → Dashboard ────────────────────────────────────────
@app.get("/")
async def root():
    return FileResponse(str(static_dir / "index.html"))


if __name__ == "__main__":
    import uvicorn
    print("Starting RBI Trader API on http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
