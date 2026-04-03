from fetch import fetch_all
from clean import clean_and_enrich
from db import save_to_db

print("=" * 40)
print("  Stock Dashboard — Data Setup")
print("=" * 40)

print("\n[1/3] Fetching stock data from yfinance...")
raw = fetch_all()

print(f"\n[2/3] Cleaning and enriching {len(raw)} rows...")
clean = clean_and_enrich(raw)

print("\n[3/3] Saving to SQLite database...")
save_to_db(clean)

print("\nSetup complete!")
print("Run: uvicorn main:app --reload")
print("Then open: http://localhost:8000/docs")