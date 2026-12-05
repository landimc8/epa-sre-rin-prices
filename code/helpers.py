"""
Shared functions for the RIN price / RFS policy project.

Origin: drafted with Claude (Anthropic) on request ("build a weekly panel of D4/D6 RIN prices, diesel, soybean oil
and policy events", then revised after the TA's feedback); reviewed and adapted by the author.
Declare this in the paper appendix (Requirements 5 and 6.6).
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

# Relative paths, so the repository runs on any machine
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

START = "2010-07-01"   # RFS2 RINs exist from July 2010 (EPA note on the price page)
END = "2026-12-31"     # take everything available, including the autumn 2026 events


def _read_volume_rows(path):
    """Cleaned rows of the EPA "RIN Transaction Volumes" export, SEPARATED RINs and D4/D6 only.

    Columns: week, Transfer Year, RIN Year, code, qap, rins. Separated RINs are the ones traded on their
    own (the ones the price table refers to); Assigned RINs travel with the fuel.
    """
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    df["week"] = pd.to_datetime(df["Transfer Date by Week"])
    df["code"] = df["Fuel (D Code)"].astype(str).str.strip().str.upper()
    df["qap"] = df["QAP Type"].astype(str).str.strip()
    df["rins"] = pd.to_numeric(df["Total RINs Traded"].astype(str).str.replace(r"[,\s]", "", regex=True),
                               errors="coerce")
    df = df[(df["Assignment"].astype(str).str.strip() == "Separated") & df["code"].isin(["D4", "D6"])]
    return df[["week", "Transfer Year", "RIN Year", "code", "qap", "rins"]]


def load_epa_rin(path=RAW / "epa_rin_prices.csv", volumes_path=RAW / "rin_volumes.csv",
                 weight_by_volume=True, fallback_prev_vintage=True):
    """Return weekly D4 and D6 prices with columns: week, d4, d6.

    Built for the EPA "RIN Price Table" export (Export Table button), which has one row per
    week x RIN vintage x D-code x QAP type, with columns:
    Transfer Date by Week, Transfer Year, RIN Year, Fuel (D Code), QAP Service Type, RIN Price.

    Main method (weight_by_volume=True and data/raw/rin_volumes.csv present): the weekly price of a D-code is
    the average over all vintages and QAP types, weighted by the separated RINs traded in each row (from the
    "RIN Transaction Volumes" export). Thin trades in a new vintage at the start of a year then carry little
    weight (a D6 vintage once printed $0.01 in January 2018 when the market was around $0.70).

    Fallback method (no volume file): current-vintage RINs only (RIN Year == Transfer Year), Q-RIN and
    Unverified averaged without weights; weeks with no current-vintage trade (first week of January) use the
    previous vintage, marked by d4_prev_vintage / d6_prev_vintage = 1.
    """
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    print("EPA file columns:", list(df.columns))

    df["week"] = pd.to_datetime(df["Transfer Date by Week"])
    df["price"] = pd.to_numeric(df["RIN Price"].astype(str).str.replace(r"[$,\s]", "", regex=True),
                                errors="coerce")
    df["code"] = df["Fuel (D Code)"].astype(str).str.strip().str.upper()
    df["qap"] = df["QAP Service Type"].astype(str).str.strip()
    df = df[df["code"].isin(["D4", "D6"])]

    flags = []
    if weight_by_volume and Path(volumes_path).exists():
        vol = _read_volume_rows(volumes_path)
        key = ["week", "Transfer Year", "RIN Year", "code", "qap"]
        merged = df.merge(vol, on=key, how="inner")
        print(f"Price rows with a matching volume row: {len(merged)} of {len(df)} (D4/D6)")
        merged["pv"] = merged["price"] * merged["rins"]
        agg = merged.groupby(["week", "code"]).agg(pv=("pv", "sum"), rins=("rins", "sum"))
        out = (agg["pv"] / agg["rins"]).unstack("code")
    else:
        if weight_by_volume:
            print(f"WARNING: {volumes_path} not found: using current-vintage prices without volume weights")

        def weekly(d):
            return d.pivot_table(index="week", columns="code", values="price", aggfunc="mean")

        cur = weekly(df[df["RIN Year"] == df["Transfer Year"]])
        if fallback_prev_vintage:
            prev = weekly(df[df["RIN Year"] == df["Transfer Year"] - 1])
            out = cur.combine_first(prev)
            for c in ["D4", "D6"]:
                out[f"{c.lower()}_prev_vintage"] = (cur[c].reindex(out.index).isna() & out[c].notna()).astype(int)
            flags = ["d4_prev_vintage", "d6_prev_vintage"]
        else:
            out = cur

    out = out.rename(columns={"D4": "d4", "D6": "d6"}).reset_index()
    out.columns.name = None
    out = out[(out["week"] >= START) & (out["week"] <= END)].sort_values("week").reset_index(drop=True)
    return out[["week", "d4", "d6"] + flags]


def load_rin_volumes(path=RAW / "rin_volumes.csv"):
    """Return weekly traded volume of SEPARATED D4 and D6 RINs, in million RINs: week, d4_volume, d6_volume.

    Built for the EPA "RIN Transaction Volumes" table export, one row per week x RIN vintage x D-code x
    Assignment x QAP type, with columns: Transfer Date by Week, Transfer Year, RIN Year, Fuel (D Code),
    Assignment, QAP Type, Total RINs Traded.

    Choices (state them in the paper):
      - keep Separated RINs only (see _read_volume_rows);
      - sum over all vintages and QAP types (total trading activity of the week);
      - weeks that straddle New Year are split by transfer year in the export: the two parts are summed.
    Volume trends strongly upward over 2010-2026: the panel builds a relative, lagged feature (d4_volume_rel_lag1).
    Do not use the raw or same-week volume as a model feature.
    """
    df = _read_volume_rows(path)
    out = (df.pivot_table(index="week", columns="code", values="rins", aggfunc="sum")
             .div(1e6)
             .rename(columns={"D4": "d4_volume", "D6": "d6_volume"})
             .reset_index())
    out.columns.name = None
    out = out[(out["week"] >= START) & (out["week"] <= END)].sort_values("week").reset_index(drop=True)
    return out[["week", "d4_volume", "d6_volume"]]


def load_control(name):
    """Load a control series from data/raw/ and return columns: date, <name>.

    Looks for, in this order:
      - <name>_daily.csv : FRED download, Yahoo Finance download (uses Close), or 01_get_data.py output
      - <name>_monthly.csv : two columns (date, value), e.g. USDA ERS monthly soybean oil price.
        Each week takes the value of the latest month on or before its Friday.
      - <name>.xls / <name>.xlsx : EIA "Download Series History" file (sheet "Data 1", 2 title rows).
        diesel.xls is the weekly New York Harbor ULSD spot price, $/gal (EIA series EER_EPD2DXL0_PF4_Y35NY_DPG), dated by Friday.
    If both a daily and a monthly file exist, the daily one is used.
    """
    csvs = [p for p in (RAW / f"{name}_daily.csv", RAW / f"{name}_monthly.csv") if p.exists()]
    excel = [p for p in (RAW / f"{name}.xls", RAW / f"{name}.xlsx") if p.exists()]
    if csvs:
        df = pd.read_csv(csvs[0])
        print(f"{name}: using {csvs[0].name}")
    elif excel:
        df = pd.read_excel(excel[0], sheet_name="Data 1", skiprows=2)
        print(f"{name}: using {excel[0].name}")
    else:
        raise FileNotFoundError(f"No file for {name} in {RAW}: expected {name}_daily.csv, {name}_monthly.csv or {name}.xls")

    date_col = df.columns[0]
    value_col = "Close" if "Close" in df.columns else df.columns[-1]
    out = pd.DataFrame({
        "date": pd.to_datetime(df[date_col], errors="coerce", utc=True).dt.tz_localize(None).dt.normalize(),
        name: pd.to_numeric(df[value_col].astype(str).str.replace(",", ""), errors="coerce"),
    })
    return out.dropna().sort_values("date").reset_index(drop=True)


def grant_rate(full, partial, denied):
    """Share of eligible petitions granted. A 50 % partial exemption counts as half a grant.
    Ineligible petitions are left out of the denominator. Change this rule here if you choose another."""
    decided = full + partial + denied
    return (full + 0.5 * partial) / decided if decided > 0 else float("nan")


def week_of(dates, weeks):
    """Map each date to the EPA week (Monday label) that contains it.

    Returns an array in the same order as `dates`. Dates before the first week or on/after
    the end of the last week come back as NaT (no matching week in the data).
    """
    d = pd.DataFrame({"date": pd.to_datetime(pd.Series(list(dates))).astype("datetime64[ns]")})
    if d.empty:
        return np.array([], dtype="datetime64[ns]")
    d["pos"] = range(len(d))
    d = d.sort_values("date")
    w = pd.DataFrame({"week": pd.to_datetime(pd.Series(weeks)).astype("datetime64[ns]").drop_duplicates().sort_values()})
    m = pd.merge_asof(d, w, left_on="date", right_on="week", direction="backward")
    m.loc[m["date"] >= m["week"] + pd.Timedelta(days=7), "week"] = pd.NaT
    return m.sort_values("pos")["week"].to_numpy()


def load_events():
    """All policy events in one table: date, kind ("sre" or "other"), label, grant_rate (SRE only, else NaN).

    SRE decision batches come from data/raw/sre_decisions.csv, other RFS / 45Z announcements and court rulings
    from data/raw/other_rfs_events.csv (optional).
    """
    sre = pd.read_csv(RAW / "sre_decisions.csv", parse_dates=["announcement_date"])
    ev = [pd.DataFrame({"date": sre["announcement_date"], "kind": "sre", "label": sre["batch"],
                        "grant_rate": [grant_rate(f, p, d) for f, p, d in zip(sre["full"], sre["partial"], sre["denied"])]})]
    path = RAW / "other_rfs_events.csv"
    if path.exists():
        o = pd.read_csv(path, parse_dates=["announce_date"])
        label = o["event_id"] if "event_id" in o else o["event_type"]
        ev.append(pd.DataFrame({"date": o["announce_date"], "kind": "other", "label": label, "grant_rate": np.nan}))
    return pd.concat(ev, ignore_index=True).sort_values("date").reset_index(drop=True)


def load_stocks(path=RAW / "stocks_daily.csv"):
    """Daily adjusted close, one column per ticker (written by 01_get_data.py), indexed by date."""
    return pd.read_csv(path, index_col="date", parse_dates=True).sort_index()


def load_market(path=RAW / "market_daily.csv"):
    """Daily close of the market index (written by 01_get_data.py) as a Series indexed by date."""
    df = pd.read_csv(path, parse_dates=["date"]).dropna(subset=["Close"]).sort_values("date")
    return df.set_index("date")["Close"]


def event_reactions(px, market, event_dates, window=(0, 1)):
    """Market-adjusted reaction of each stock around each event date.

    For every event date and every stock: the sum of daily log returns minus the market's daily log return,
    from trading day window[0] to window[1], where day 0 is the first trading day on or after the event date
    (window (0, 1) covers the announcement day and the next day, so an announcement after the close is included).
    Returns a long table: event_date, firm, car. Reactions with a missing day are dropped.
    """
    ret = np.log(px).diff()
    ex = ret.sub(np.log(market.reindex(px.index)).diff(), axis=0)
    idx, rows = ex.index, []
    for d in pd.to_datetime(pd.Series(list(event_dates))).drop_duplicates():
        pos = idx.searchsorted(d)
        if pos + window[0] < 1 or pos + window[1] >= len(idx):
            continue
        sl = ex.iloc[pos + window[0]: pos + window[1] + 1]
        car = sl.sum(min_count=len(sl))
        rows += [{"event_date": d, "firm": f, "car": v} for f, v in car.items()]
    return pd.DataFrame(rows, columns=["event_date", "firm", "car"]).dropna()


def event_level_summary(reactions):
    """Stock reactions summarised by EVENT, because firms react to the same news on the same day.

    `reactions` is the table written by 03_stock_reactions.py (columns event_date, kind, car, ...).
    Step 1: average the reaction over firms, so each event counts once.
    Step 2: for each kind of event, the mean over events, the spread, and a t-test of "mean = 0" with
    (number of events - 1) degrees of freedom. Returns (one row per event, one row per kind).
    """
    ev = (reactions.groupby(["event_date", "kind", "label"], as_index=False)
                   .agg(mean_car=("car", "mean"), firms=("car", "count")))
    rows = []
    for kind, g in ev.groupby("kind"):
        n, m, s = len(g), g["mean_car"].mean(), g["mean_car"].std(ddof=1)
        t = m / (s / np.sqrt(n)) if n > 1 and s > 0 else np.nan
        p = 2 * stats.t.sf(abs(t), n - 1) if n > 1 and np.isfinite(t) else np.nan
        rows.append({"kind": kind, "events": n, "mean_car": m, "sd_across_events": s, "t": t, "p_value": p})
    return ev, pd.DataFrame(rows)


def missing_report(df):
    """Print the size of the panel and how many weeks are missing per column."""
    print(f"\nRows: {len(df)}  ({df['week'].min().date()} to {df['week'].max().date()})")
    print("Missing values per column:\n" + df.isna().sum().to_string())
    for col in ["d4", "d6", "diesel", "soy_oil"]:
        gaps = df.loc[df[col].isna(), "week"]
        if len(gaps):
            print(f"  {col}: missing between {gaps.min().date()} and {gaps.max().date()} ({len(gaps)} weeks)")
