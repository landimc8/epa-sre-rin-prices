"""
Stage 1: download the soybean oil series from Yahoo Finance and save it in data/raw/.

Outputs: data/raw/soy_oil_daily.csv
The EPA price and volume tables, the EIA diesel file and the lists of policy dates are downloaded by hand
(the EPA dashboard has no download link): see the README for the steps and the download dates.

Data: Yahoo Finance through the yfinance package (Apache-2.0 licensed tool). Yahoo's terms do not allow redistribution of the
data, so the output file is NOT stored in the repository (see .gitignore): run this script first to create it.

Origin: drafted with Claude (Anthropic); reviewed by the author.
"""
import datetime as dt
import yfinance as yf
from helpers import RAW

START = "2010-01-01"
END = "2026-11-01"

RAW.mkdir(parents=True, exist_ok=True)

# Soybean oil futures (front month, quoted in US cents per pound)
soy = yf.download("ZL=F", start=START, end=END, auto_adjust=False, progress=False)
soy.columns = soy.columns.get_level_values(0)          # flatten the column names
soy = soy[["Close"]].reset_index().rename(columns={"Date": "date"})
soy.to_csv(RAW / "soy_oil_daily.csv", index=False)
print(f"soy_oil_daily.csv: {len(soy)} rows, {soy['date'].min().date()} to {soy['date'].max().date()}")

print("Downloaded on", dt.date.today())