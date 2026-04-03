import sqlite3
import pandas as pd

DB_PATH = "stocks.db"


def save_to_db(df):
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("stock_data", conn, if_exists="replace", index=False)
    conn.close()
    print(f"Saved {len(df)} rows to {DB_PATH}")


def get_connection():
    return sqlite3.connect(DB_PATH)


if __name__ == "__main__":
    clean = pd.read_csv("clean_data.csv")
    save_to_db(clean)
