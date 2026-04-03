# StockLens — NSE Stock Intelligence Dashboard

A mini financial data platform built with FastAPI, SQLite, and Chart.js that fetches, cleans, and visualizes real NSE stock data. Features include live prices, full symbol search across all NSE companies, market indices, top movers insights, and bhavcopy export.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Data | `yfinance`, `pandas` ,`Python-3.11.X`|
| Backend | `FastAPI`, `SQLite` |
| Frontend | HTML + Chart.js (no framework) |

---

## Setup

**1. Install dependencies**
```bash
pip install -r requirements.txt
```

**2. Fetch, clean, and store data** (run once)
```bash
python setup.py
```

**3. Start the API**
```bash
uvicorn main:app --reload
```

**4. Open the dashboard**

Visit: [http://localhost:8000](http://localhost:8000)

Swagger docs: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Serves the dashboard frontend |
| `/companies` | GET | List all available companies in the database |
| `/search?q={query}` | GET | Search all NSE listed companies by symbol or name |
| `/data/{symbol}` | GET | Last 30 days of OHLCV stock data with metrics |
| `/summary/{symbol}` | GET | 52-week high, low, average close, and volatility |
| `/live/{symbol}` | GET | Live price with change (30s cache) |
| `/add-stock/{symbol}` | POST | Fetch and store a new NSE stock into the database |
| `/compare?symbol1={sym1}&symbol2={sym2}` | GET | Compare closing prices of two stocks |
| `/indices` | GET | NIFTY 50, SENSEX, BANK NIFTY, NIFTY IT indices |
| `/insights/top-movers` | GET | Top gainers, losers, and most volatile stocks |
| `/bhavcopy` | GET | Download today's full data as Bhavcopy CSV |

---

## Metrics Explained

| Metric | Formula | What it tells you |
|--------|---------|-------------------|
| `daily_return` | `(close - open) / open` | How much the stock moved today |
| `ma_7` | 7-day rolling average of close | Smoothed trend line |
| `week52_high/low` | Max/Min over full dataset | Full-year price range |
| `volatility_30d` | Std dev of daily returns (30 days) | Risk score — higher = riskier |

---

## Custom Metric — Volatility Score

The `volatility_30d` is the standard deviation of daily returns over a 30-day rolling window. A score of `0.015` means the stock typically moves ±1.5% per day. This is a standard measure of financial risk used in portfolio management.

---

## Project Structure

```
stock_dashboard/
├── fetch.py          # Downloads raw data from yfinance
├── clean.py          # Cleans data and adds metrics
├── db.py             # SQLite connection and storage
├── setup.py          # One-command data pipeline
├── main.py           # FastAPI application
├── requirements.txt
├── static/
│   └── index.html    # Dashboard frontend
└── README.md
```

---

## Limitations

- **Data Updates**: The application relies on yfinance API for fetching stock data. If yfinance servers are unresponsive or block requests, new stocks cannot be added or updated. Live prices may fall back to cached database data.
- **Ticker Availability**: Some NSE tickers may not be available on yfinance if their servers do not provide the data or if the symbol format is incorrect.
- **Real-time Data**: Live prices are cached for 30 seconds to avoid rate limits, but may not reflect the absolute latest market data.
- **Coverage**: Only stocks that can be fetched via yfinance are supported; the app does not have direct NSE API access.

---

## Companies Covered

INFY · TCS · RELIANCE · WIPRO · HDFCBANK · ITC

---

Built for the JarNox Software Internship Assignment.
