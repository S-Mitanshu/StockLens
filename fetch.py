"""
fetch.py
Fetches historical OHLCV data for NSE stocks using direct HTTP requests.
Falls back to mock data if network is unavailable.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from nse_data import fetch_historical, fetch_nse_symbol_list, get_fallback_symbols

# Default companies to pre-load into the database
DEFAULT_SYMBOLS = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "HINDUNILVR", "ITC", "SBIN", "BHARTIARTL", "WIPRO",
    "LT", "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN",
    "BAJFINANCE", "HCLTECH", "NTPC", "ONGC", "TATAMOTORS"
]


def fetch_all(symbols: list = None) -> pd.DataFrame:
    if symbols is None:
        symbols = DEFAULT_SYMBOLS

    # Try to get full company names from NSE list
    nse_df = fetch_nse_symbol_list()
    name_map = dict(zip(nse_df["symbol"], nse_df["company_name"]))

    all_data = []
    failed = []

    for symbol in symbols:
        company_name = name_map.get(symbol, symbol)
        print(f"Fetching {symbol} ({company_name})...")
        df = fetch_historical(symbol, period_days=365)

        if df.empty:
            print(f"  No data — queuing for mock fallback.")
            failed.append((symbol, company_name))
            continue

        df["company_name"] = company_name
        all_data.append(df)
        print(f"  Got {len(df)} rows.")

    if failed:
        print(f"\n{len(failed)} symbols failed — generating realistic mock data...")
        mock = generate_mock_data(failed)
        all_data.append(mock)

    if not all_data:
        print("All fetches failed — using full mock dataset.")
        all_names = [(s, name_map.get(s, s)) for s in symbols]
        return generate_mock_data(all_names)

    result = pd.concat(all_data, ignore_index=True)
    result = result[["date", "symbol", "company_name", "open", "high", "low", "close", "volume"]]
    return result


def generate_mock_data(symbol_name_pairs: list) -> pd.DataFrame:
    """
    Realistic mock OHLCV data using a random walk model.
    Base prices are approximate real NSE values.
    """
    BASE_PRICES = {
        "RELIANCE": 2900, "TCS": 3800, "HDFCBANK": 1620,
        "INFY": 1450, "ICICIBANK": 1050, "HINDUNILVR": 2400,
        "ITC": 440, "SBIN": 780, "BHARTIARTL": 1600, "WIPRO": 480,
        "LT": 3500, "AXISBANK": 1100, "MARUTI": 12000, "SUNPHARMA": 1700,
        "TITAN": 3200, "BAJFINANCE": 7000, "HCLTECH": 1600, "NTPC": 360,
        "ONGC": 280, "TATAMOTORS": 950,
    }
    np.random.seed(42)
    rows = []
    end = datetime.today()

    for symbol, company_name in symbol_name_pairs:
        base = BASE_PRICES.get(symbol, 1000)
        price = float(base)
        for i in range(252):
            date = end - timedelta(days=252 - i)
            if date.weekday() >= 5:
                continue
            chg = np.random.normal(0.0003, 0.013)
            open_p  = round(price, 2)
            close_p = round(price * (1 + chg), 2)
            high_p  = round(max(open_p, close_p) * (1 + abs(np.random.normal(0, 0.005))), 2)
            low_p   = round(min(open_p, close_p) * (1 - abs(np.random.normal(0, 0.005))), 2)
            volume  = int(np.random.randint(500_000, 15_000_000))
            rows.append({
                "date": date.strftime("%Y-%m-%d"),
                "symbol": symbol,
                "company_name": company_name,
                "open": open_p, "high": high_p,
                "low": low_p,  "close": close_p,
                "volume": volume
            })
            price = close_p

    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = fetch_all()
    df.to_csv("raw_data.csv", index=False)
    print(f"\nSaved {len(df)} rows for {df['symbol'].nunique()} companies.")