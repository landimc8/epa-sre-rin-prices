"""
Stage 1: download the market series that come from Yahoo Finance and save them in data/raw/.

Outputs: data/raw/soy_oil_daily.csv, data/raw/stocks_daily.csv, data/raw/market_daily.csv
The EPA price and volume tables, the EIA diesel file and the lists of policy dates are downloaded by hand
(the EPA dashboard has no download link): see the README for the steps and the download dates.

Data: Yahoo Finance through the yfinance package (Apache-2.0 licensed tool). Yahoo's terms do not allow redistribution of the
data, so the three output files are NOT stored in the repository (see .gitignore): run this script first to create them.

Origin: drafted with Claude (Anthropic); reviewed by the author.
"""
import datetime as dt
import yfinance as yf
from helpers import RAW

START = "2010-01-01"
END = "2026-11-01"
# Candidate refiner and biofuel securities (US refiners and listed biofuel producers and traders).
# A ticker with no data (delisted, renamed) is reported below and left out of the file.
TICKERS = ["PBF", "DK", "CVI", "PARR", "CLMT", "DINO", "VLO", "MPC", "PSX",
           "DAR", "GPRE", "REX", "GEVO", "ALTO", "FF", "AMTX", "ADM", "BG"]
MARKET = "^GSPC"    # market index used to adjust stock returns (S&P 500)

RAW.mkdir(parents=True, exist_ok=True)

# 1. Soybean oil futures (front month, quoted in US cents per pound)
soy = yf.download("ZL=F", start=START, end=END, auto_adjust=False, progress=False)
soy.columns = soy.columns.get_level_values(0)          # flatten the column names
soy = soy[["Close"]].reset_index().rename(columns={"Date": "date"})
soy.to_csv(RAW / "soy_oil_daily.csv", index=False)
print(f"soy_oil_daily.csv: {len(soy)} rows, {soy['date'].min().date()} to {soy['date'].max().date()}")

# 2. Market index (to compute market-adjusted stock returns around events)
mkt = yf.download(MARKET, start=START, end=END, auto_adjust=False, progress=False)
mkt.columns = mkt.columns.get_level_values(0)
mkt = mkt[["Close"]].reset_index().rename(columns={"Date": "date"})
mkt.to_csv(RAW / "market_daily.csv", index=False)
print(f"market_daily.csv ({MARKET}): {len(mkt)} rows, {mkt['date'].min().date()} to {mkt['date'].max().date()}")

# 3. Refiner and biofuel stocks: daily adjusted close, one column per ticker
if TICKERS:
    px = yf.download(TICKERS, start=START, end=END, auto_adjust=True, progress=False)["Close"]
    px.index.name = "date"
    empty = [t for t in TICKERS if t not in px.columns or px[t].dropna().empty]
    if empty:
        print("WARNING: no data for these tickers (delisted, renamed or misspelled):", empty)
    px = px.drop(columns=[t for t in empty if t in px.columns])
    px.to_csv(RAW / "stocks_daily.csv")
    print(f"stocks_daily.csv: {px.shape[0]} days x {px.shape[1]} securities, "
          f"{px.index.min().date()} to {px.index.max().date()}")
else:
    print("TICKERS is empty: no stock file written")

print("Downloaded on", dt.date.today())
