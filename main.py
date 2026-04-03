from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
import pandas as pd
import yfinance as yf
from db import get_connection
from nse_symbols import NSE_COMPANIES
import os, io, time

app = FastAPI(
    title="StockLens — NSE Intelligence Dashboard",
    description="NSE stock platform with live prices, full symbol search, indices, and bhavcopy.",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

_price_cache: dict = {}
_index_cache: dict = {"data": [], "ts": 0}
CACHE_TTL = 30


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def fetch_live(symbol: str) -> dict:
    """Fetch live price using SYMBOL.NS — falls back to DB if yfinance blocked."""
    now = time.time()
    if symbol in _price_cache and now - _price_cache[symbol]["ts"] < CACHE_TTL:
        return _price_cache[symbol]["data"]

    ns = f"{symbol}.NS"
    try:
        info    = yf.Ticker(ns).fast_info
        price   = round(float(info.last_price), 2)
        prev    = round(float(info.previous_close), 2)
        change  = round(price - prev, 2)
        chg_pct = round((price - prev) / prev * 100, 2) if prev else 0.0
        data = {
            "symbol": symbol, "price": price,
            "open": round(float(info.open), 2),
            "day_high": round(float(info.day_high), 2),
            "day_low":  round(float(info.day_low), 2),
            "prev_close": prev, "change": change, "change_pct": chg_pct,
            "source": "live", "cached_at": int(now)
        }
    except Exception:
        df = query(
            "SELECT close, open, high, low FROM stock_data WHERE symbol=? ORDER BY date DESC LIMIT 2",
            (symbol,)
        )
        if df.empty:
            return {}
        r0 = df.iloc[0]
        r1 = df.iloc[1] if len(df) > 1 else df.iloc[0]
        price   = float(r0["close"])
        prev    = float(r1["close"])
        change  = round(price - prev, 2)
        chg_pct = round((price - prev) / prev * 100, 2) if prev else 0.0
        data = {
            "symbol": symbol, "price": price,
            "open": float(r0["open"]),
            "day_high": float(r0["high"]),
            "day_low":  float(r0["low"]),
            "prev_close": prev, "change": change, "change_pct": chg_pct,
            "source": "db_fallback", "cached_at": int(now)
        }

    _price_cache[symbol] = {"ts": now, "data": data}
    return data


# ── Serve frontend ─────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def root():
    if os.path.exists("static/index.html"):
        return FileResponse("static/index.html")
    return {"message": "API running — visit /docs"}


# ── 1. Companies in DB ─────────────────────────────────────────────────────────
@app.get("/companies", summary="List companies currently in the database")
def get_companies():
    df = query("SELECT DISTINCT symbol, company_name FROM stock_data ORDER BY symbol")
    return df.to_dict(orient="records")


# ── 2. Search ALL NSE listed companies (100+) ──────────────────────────────────
@app.get("/search", summary="Search all NSE listed companies by symbol or name")
def search(q: str = Query(..., min_length=1)):
    q_up = q.upper().strip()
    db_syms = _get_db_symbols()
    results = [
        {"symbol": sym, "company_name": name, "in_db": sym in db_syms}
        for sym, name in NSE_COMPANIES.items()
        if q_up in sym or q_up in name.upper()
    ]
    return results[:15]


def _get_db_symbols() -> set:
    df = query("SELECT DISTINCT symbol FROM stock_data")
    return set(df["symbol"].tolist()) if not df.empty else set()


# ── 3. Last 30 days OHLCV + metrics ───────────────────────────────────────────
@app.get("/data/{symbol}", summary="Last 30 days of stock data")
def get_data(symbol: str):
    symbol = symbol.upper()
    df = query(
        """SELECT date,open,high,low,close,volume,daily_return,ma_7,volatility_30d
           FROM stock_data WHERE symbol=? ORDER BY date DESC LIMIT 30""",
        (symbol,)
    )
    if df.empty:
        raise HTTPException(404, f"'{symbol}' not in database. Use search to add it.")
    return df.to_dict(orient="records")


# ── 4. Summary ─────────────────────────────────────────────────────────────────
@app.get("/summary/{symbol}", summary="52-week stats for a symbol")
def get_summary(symbol: str):
    symbol = symbol.upper()
    df = query(
        """SELECT symbol, company_name,
              ROUND(MAX(week52_high),2)     AS week52_high,
              ROUND(MIN(week52_low),2)      AS week52_low,
              ROUND(AVG(close),2)           AS avg_close,
              ROUND(AVG(volatility_30d),4)  AS avg_volatility,
              ROUND(MAX(close),2)           AS latest_close,
              MAX(date)                     AS latest_date
           FROM stock_data WHERE symbol=?
           GROUP BY symbol, company_name""",
        (symbol,)
    )
    if df.empty:
        raise HTTPException(404, f"'{symbol}' not found.")
    return df.to_dict(orient="records")[0]


# ── 5. Live price (30s cache, SYMBOL.NS format) ────────────────────────────────
@app.get("/live/{symbol}", summary="Live price refreshed every 30s")
def live_price(symbol: str):
    symbol = symbol.upper()
    data = fetch_live(symbol)
    if not data:
        raise HTTPException(404, f"Could not fetch live data for '{symbol}'.")
    return data


# ── 6. Add a new stock to DB on-the-fly ───────────────────────────────────────
@app.post("/add-stock/{symbol}", summary="Fetch and store a new NSE stock into the DB")
def add_stock(symbol: str):
    symbol = symbol.upper()
    from fetch import fetch_symbol
    from clean import clean_and_enrich
    from db import get_connection as gc

    existing = query("SELECT COUNT(*) as c FROM stock_data WHERE symbol=?", (symbol,))
    if existing.iloc[0]["c"] > 0:
        return {"status": "already_exists", "symbol": symbol,
                "company_name": NSE_COMPANIES.get(symbol, symbol)}

    df = fetch_symbol(symbol)
    if df is None or df.empty:
        raise HTTPException(400, f"Could not fetch '{symbol}.NS'. Verify the symbol exists on NSE.")

    df = clean_and_enrich(df)
    conn = gc()
    df.to_sql("stock_data", conn, if_exists="append", index=False)
    conn.close()
    return {"status": "added", "symbol": symbol,
            "company_name": NSE_COMPANIES.get(symbol, symbol), "rows": len(df)}


# ── 7. Compare two stocks ──────────────────────────────────────────────────────
@app.get("/compare", summary="Compare closing prices of two stocks")
def compare(symbol1: str, symbol2: str):
    results = {}
    for sym in [symbol1.upper(), symbol2.upper()]:
        df = query(
            "SELECT date,close,daily_return,ma_7 FROM stock_data WHERE symbol=? ORDER BY date DESC LIMIT 30",
            (sym,)
        )
        if df.empty:
            raise HTTPException(404, f"'{sym}' not found in database.")
        results[sym] = df.to_dict(orient="records")
    return results


# ── 8. Market indices (SYMBOL.NS not used — indices use ^ prefix) ──────────────
@app.get("/indices", summary="NIFTY 50, SENSEX, BANK NIFTY, NIFTY IT")
def get_indices():
    now = time.time()
    if now - _index_cache["ts"] < CACHE_TTL and _index_cache["data"]:
        return _index_cache["data"]

    INDEX_MAP = {
        "NIFTY 50":   "^NSEI",
        "SENSEX":     "^BSESN",
        "BANK NIFTY": "^NSEBANK",
        "NIFTY IT":   "^CNXIT",
    }
    FALLBACK = {
        "NIFTY 50":   {"price": 22500.00, "change": 0.0, "change_pct": 0.0},
        "SENSEX":     {"price": 74200.00, "change": 0.0, "change_pct": 0.0},
        "BANK NIFTY": {"price": 48100.00, "change": 0.0, "change_pct": 0.0},
        "NIFTY IT":   {"price": 35800.00, "change": 0.0, "change_pct": 0.0},
    }

    results = []
    for name, ticker_sym in INDEX_MAP.items():
        try:
            info  = yf.Ticker(ticker_sym).fast_info
            price = round(float(info.last_price), 2)
            prev  = round(float(info.previous_close), 2)
            chg   = round(price - prev, 2)
            chgp  = round((price - prev) / prev * 100, 2) if prev else 0.0
            results.append({"name": name, "price": price,
                             "change": chg, "change_pct": chgp, "source": "live"})
        except Exception:
            fb = FALLBACK[name]
            results.append({"name": name, **fb, "source": "fallback",
                            "note": "yfinance unavailable — reference value shown"})

    _index_cache["data"] = results
    _index_cache["ts"]   = now
    return results


# ── 9. Top movers ──────────────────────────────────────────────────────────────
@app.get("/insights/top-movers", summary="Top gainers, losers, and most volatile")
def top_movers():
    df = query(
        """SELECT symbol, company_name, close, daily_return, volatility_30d
           FROM stock_data
           WHERE date = (SELECT MAX(date) FROM stock_data)
           ORDER BY daily_return DESC"""
    )
    if df.empty:
        raise HTTPException(404, "No data available.")
    return {
        "top_gainers":  df.head(3).to_dict(orient="records"),
        "top_losers":   df.tail(3).to_dict(orient="records"),
        "most_active":  df.sort_values("volatility_30d", ascending=False)
                          .head(3).to_dict(orient="records")
    }


# ── 10. Bhavcopy CSV export ────────────────────────────────────────────────────
@app.get("/bhavcopy", summary="Download today's full data as Bhavcopy CSV")
def bhavcopy():
    df = query(
        """SELECT symbol, company_name, open, high, low, close, volume,
                  daily_return, ma_7, week52_high, week52_low, volatility_30d, date
           FROM stock_data
           WHERE date = (SELECT MAX(date) FROM stock_data)
           ORDER BY symbol"""
    )
    if df.empty:
        raise HTTPException(404, "No data available for export.")

    df["daily_return"]   = (df["daily_return"] * 100).round(2)
    df["volatility_30d"] = (df["volatility_30d"] * 100).round(4)
    df.rename(columns={
        "daily_return":   "daily_return_%",
        "volatility_30d": "volatility_30d_%"
    }, inplace=True)

    out = io.StringIO()
    df.to_csv(out, index=False)
    out.seek(0)
    date_str = df["date"].iloc[0][:10].replace("-", "")

    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=bhavcopy_{date_str}.csv"}
    )