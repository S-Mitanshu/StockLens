import pandas as pd


def clean_and_enrich(df):
    # Fix date format and remove timezone info
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    df = df.sort_values(["symbol", "date"]).reset_index(drop=True)

    # Drop rows with missing price data
    df = df.dropna(subset=["open", "close", "high", "low"])

    # Daily Return: how much did the stock move today?
    df["daily_return"] = (df["close"] - df["open"]) / df["open"]

    # 7-Day Moving Average: smooths noise, reveals trend
    df["ma_7"] = (
        df.groupby("symbol")["close"]
        .transform(lambda x: x.rolling(7, min_periods=1).mean())
    )

    # 52-Week High and Low: per symbol
    df["week52_high"] = (
        df.groupby("symbol")["high"]
        .transform("max")
    )
    df["week52_low"] = (
        df.groupby("symbol")["low"]
        .transform("min")
    )

    # Volatility Score (custom metric):
    # Standard deviation of daily returns over last 30 days
    # Higher = riskier stock
    df["volatility_30d"] = (
        df.groupby("symbol")["daily_return"]
        .transform(lambda x: x.rolling(30, min_periods=5).std())
    )

    # Round for clean display
    df = df.round({
        "open": 2, "high": 2, "low": 2, "close": 2,
        "ma_7": 2, "week52_high": 2, "week52_low": 2,
        "daily_return": 4, "volatility_30d": 4
    })

    return df


if __name__ == "__main__":
    raw = pd.read_csv("raw_data.csv")
    clean = clean_and_enrich(raw)
    clean.to_csv("clean_data.csv", index=False)
    print(clean[["symbol", "date", "close", "daily_return", "ma_7", "volatility_30d"]].tail(12).to_string())
    print(f"\nTotal rows saved: {len(clean)}")
