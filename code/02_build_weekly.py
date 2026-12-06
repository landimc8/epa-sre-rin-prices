"""
Stage 2: build the weekly panel (one row per EPA RIN week) and save it.

Reads:  data/raw/ epa_rin_prices.csv, rin_volumes.csv, diesel.xls, soy_oil_daily.csv, sre_decisions.csv,
        other_rfs_events.csv (optional), fr_rfs_documents.csv (from fetch_fr_rfs_events.py)
Output: data/processed/weekly_panel.csv

Origin: drafted with Claude (Anthropic) and revised after the TA's feedback (weekly panel from 2010, policy
events from the Federal Register, log changes); reviewed by the author
"""
import numpy as np
import pandas as pd
from code.helpers import (RAW, PROCESSED, load_epa_rin, load_rin_volumes, load_control, grant_rate,
                     week_of, missing_report)

PROCESSED.mkdir(parents=True, exist_ok=True)

# 1. Backbone: the EPA weekly RIN prices set the calendar
# Weekly price = volume-weighted average over vintages and QAP types of separated RINs (needs data/raw/rin_volumes.csv;
# without it, helpers.py falls back to current-vintage prices and says so).
panel = load_epa_rin()
assert panel["week"].is_unique, "duplicate weeks in the RIN data"

# 1b. Trading volume of separated RINs (optional file: data/raw/rin_volumes.csv)
if (RAW / "rin_volumes.csv").exists():
    panel = panel.merge(load_rin_volumes(), on="week", how="left")
else:
    print("WARNING: data/raw/rin_volumes.csv not found: building the panel without volumes")

# 2. Controls: last available price on or before the Friday of each RIN week
#    (EPA labels weeks by Monday; diesel is the weekly New York Harbor ULSD spot price dated by Friday, soy oil is daily)
panel["week_friday"] = panel["week"] + pd.Timedelta(days=4)
for name in ["diesel", "soy_oil"]:
    s = load_control(name)
    # tolerance: never carry a value more than ~1 month forward (a series that ends stays missing after it ends)
    panel = pd.merge_asof(panel, s, left_on="week_friday", right_on="date", direction="backward",
                          tolerance=pd.Timedelta(days=35)).drop(columns="date")
panel = panel.drop(columns="week_friday")

# 3. Events: SRE decision batches + other RFS announcements, each mapped to the EPA week that contains it.
#    EPA labels each week by its Monday ("Transfer Date by Week"). A Friday announcement leaves only one
#    trading day in that week, so the "next week" flags catch late-week announcements.
one_week = pd.Timedelta(days=7)

sre = pd.read_csv(RAW / "sre_decisions.csv", parse_dates=["announcement_date"]).sort_values("announcement_date")
sre["grant_rate"] = [grant_rate(f, p, d) for f, p, d in zip(sre["full"], sre["partial"], sre["denied"])]
sre["week"] = week_of(sre["announcement_date"], panel["week"])

other_path = RAW / "other_rfs_events.csv"
if other_path.exists():
    other = pd.read_csv(other_path, parse_dates=["announce_date"])
else:
    print("WARNING: data/raw/other_rfs_events.csv not found: building the panel with SRE flags only")
    other = pd.DataFrame({"announce_date": pd.to_datetime([]), "event_type": []})
other["week"] = week_of(other["announce_date"], panel["week"])

sre_w, other_w = sre["week"].dropna(), other["week"].dropna()
panel["decision_week"] = panel["week"].isin(sre_w).astype(int)
panel["decision_next_week"] = panel["week"].isin(sre_w + one_week).astype(int)
panel["other_event_week"] = panel["week"].isin(other_w).astype(int)
panel["other_event_next_week"] = panel["week"].isin(other_w + one_week).astype(int)

# One row per week even if two batches fall in the same week
sre_by_week = (sre.dropna(subset=["week"])
                  .groupby("week")
                  .agg(grant_rate=("grant_rate", "mean"), batch=("batch", " + ".join))
                  .reset_index())
panel = panel.merge(sre_by_week, on="week", how="left")
panel["grant_rate"] = panel["grant_rate"].fillna(0.0)   # read together with decision_week: 0 = no decision
panel["post_aug2025"] = (panel["week"] >= "2025-08-01").astype(int)   # lenient SRE era
# Weeks around the New Year show larger moves (vintage mix changes): week containing 1 January + the next 3 weeks
panel["year_start"] = ((panel["week"] + pd.Timedelta(days=6)).dt.day_of_year <= 28).astype(int)

# 3b. Federal Register: every policy-relevant EPA RFS document since 2010 (data/raw/fr_rfs_documents.csv,
#     built and categorized by fetch_fr_rfs_events.py). Admin and off-topic documents are excluded.
#     Dated by Federal Register publication, which can lag EPA's own announcement by days or weeks:
#     a known limitation, and the reason the hand-dated SRE and other-event flags above are kept.
FR_CATS = ["volumes", "sre", "waiver", "pathway", "program_rule", "litigation", "compliance_deadline"]
fr_path = RAW / "fr_rfs_documents.csv"
if fr_path.exists():
    fr = pd.read_csv(fr_path, parse_dates=["publication_date"])
    fr = fr[fr["category"].isin(FR_CATS)].copy()
    fr["week"] = week_of(fr["publication_date"], panel["week"])
    counts = (pd.crosstab(fr["week"], fr["category"])
                .reindex(columns=FR_CATS, fill_value=0)
                .add_prefix("fr_n_"))
    panel = panel.merge(counts, left_on="week", right_index=True, how="left")
    fr_cols = [f"fr_n_{c}" for c in FR_CATS]
    panel[fr_cols] = panel[fr_cols].fillna(0).astype(int)
    panel["fr_event_week"] = (panel[fr_cols].sum(axis=1) > 0).astype(int)
    fr_w = panel.loc[panel["fr_event_week"] == 1, "week"]
    panel["fr_event_next_week"] = panel["week"].isin(fr_w + one_week).astype(int)

    # Weeks since the last document of each kind: continuous, never all-zero, uses only past and current weeks.
    # Before the first document of a kind, it counts weeks since the panel start (a lower bound).
    pos = np.arange(len(panel))
    for name, col in [(c, f"fr_n_{c}") for c in FR_CATS] + [("any", "fr_event_week")]:
        last = pd.Series(np.where(panel[col].to_numpy() > 0, pos, np.nan)).ffill().fillna(-1).to_numpy()
        panel[f"fr_wks_since_{name}"] = (pos - last).astype(int)
else:
    print("WARNING: data/raw/fr_rfs_documents.csv not found: run fetch_fr_rfs_events.py first")

assert panel["week"].is_unique, "a merge duplicated a week"

# 4. Weekly changes: what the models explain.
#    Log changes, because prices span 2010-2026 and a plain difference would just flag high-price years.
#    A change is only computed when the previous row is exactly one week earlier (gaps stay missing).
consecutive = panel["week"].diff().dt.days == 7
for col in ["d4", "d6", "diesel", "soy_oil"]:
    panel[f"{col}_logret"] = np.log(panel[col]).diff().where(consecutive)
for col in ["d4", "d6"]:
    panel[f"{col}_abs_logret"] = panel[f"{col}_logret"].abs()
    panel[f"{col}_lag1"] = panel[col].shift(1).where(consecutive)   # last week's price level
if "d4_volume" in panel:
    # Volume grew about 30x between 2010 and 2026, so raw volume would just act as a calendar proxy.
    # Feature for the models: LAST week's volume relative to the median of the 52 weeks before it
    # (1.0 = a normal week). It uses no information from the week being predicted.
    for col in ["d4_volume", "d6_volume"]:
        baseline = panel[col].shift(2).rolling(52, min_periods=26).median()
        panel[f"{col}_rel_lag1"] = (panel[col].shift(1) / baseline).where(consecutive)

panel.to_csv(PROCESSED / "weekly_panel.csv", index=False)

# 5. Checks to show in the five-minute conversation
missing_report(panel)
print("\nWeek spacing in days:", panel["week"].diff().dt.days.value_counts().to_dict())
print("SRE weeks:", int(panel["decision_week"].sum()), "| other-event weeks:", int(panel["other_event_week"].sum()))
if "fr_event_week" in panel:
    print("Federal Register event weeks:", int(panel["fr_event_week"].sum()),
          "| any policy event (SRE, other or FR):",
          int((panel[["decision_week", "other_event_week", "fr_event_week"]].max(axis=1)).sum()))
    print("Federal Register documents in the panel by kind:")
    print(panel[[f"fr_n_{c}" for c in FR_CATS]].sum().to_string())
    unmatched_fr = fr.loc[fr["week"].isna(), "publication_date"].dt.date.tolist()
    if unmatched_fr:
        print(f"Note: {len(unmatched_fr)} Federal Register documents fall outside the RIN weeks")
print("\nDecision weeks found:")
print(panel.loc[panel["decision_week"] == 1, ["week", "batch", "grant_rate", "d4", "d6"]].to_string(index=False))
not_matched = sorted(set(sre["batch"]) - set(panel["batch"].dropna().str.split(" \\+ ").explode()))
if not_matched:
    print("\nWARNING: these SRE batches did not land on a RIN week:", not_matched)
if len(other):
    unmatched = other.loc[other["week"].isna(), "announce_date"].dt.date.tolist()
    if unmatched:
        print("WARNING: other events not matched to a RIN week:", unmatched)
