"""
Stage 6: event-level tests of the stock reactions (each EVENT counted once, not each firm-event row).

Firms react to the same news on the same day, so the 306 firm-event rows are not independent: the real sample size is the 17 events.
Each event's reaction is the average over the 18 stocks of the market-adjusted two-day return (day 0 and day 1).

Reads:  data/processed/event_reactions.csv and event_level_car.csv (written by 03_stock_reactions.py), data/raw/other_rfs_events.csv
Writes: tables/stock_events.csv            one row per event, with its group and (for SRE decisions) the grant rate
        tables/stock_tests_by_group.csv    mean reaction by group of event: t-test (events-1 df) and exact sign-flip test
        tables/stock_sre_grant_rate.csv    SRE decisions only: reaction against grant rate, with a permutation p-value

Origin: drafted with Claude (Anthropic); reviewed by the author
"""
import itertools
import numpy as np
import pandas as pd
from scipy import stats
from code.helpers import PROCESSED, RAW, ROOT

TABLES = ROOT / "tables"
TABLES.mkdir(exist_ok=True)

lvl = pd.read_csv(PROCESSED / "event_level_car.csv", parse_dates=["event_date"])
other = pd.read_csv(RAW / "other_rfs_events.csv", parse_dates=["announce_date"]).rename(columns={"announce_date": "event_date"})
sre = pd.read_csv(RAW / "sre_decisions.csv", parse_dates=["announcement_date"]).rename(columns={"announcement_date": "event_date"})
panel = pd.read_csv(PROCESSED / "weekly_panel.csv", parse_dates=["week"])
grant = panel.dropna(subset=["batch"]).set_index("batch")["grant_rate"]

GROUP = {"rvo_proposal": "RFS volume actions", "rvo_supplemental_proposal": "RFS volume actions", "rvo_final": "RFS volume actions",
         "45z_guidance": "45Z / tax", "45z_proposed_regulation": "45Z / tax", "legislation": "45Z / tax",
         "court_ruling": "Court and compliance", "compliance_deadline": "Court and compliance"}
other["group"] = other["event_type"].map(GROUP)
ev = lvl.merge(other[["event_date", "group"]], on="event_date", how="left")
ev.loc[ev["kind"] == "sre", "group"] = "SRE decisions"
ev["grant_rate"] = ev["label"].map(grant)
ev["era"] = np.where(ev["event_date"] >= "2025-08-01", "lenient", "denial")
assert ev["group"].notna().all(), "an event has no group"
ev.sort_values("event_date").to_csv(TABLES / "stock_events.csv", index=False)


def flip_p(x):
    """Exact sign-flip test of mean = 0 (every combination of signs; 2^n, n <= 17)."""
    x = np.asarray(x, float)
    obs = abs(x.mean())
    sims = np.array([abs((np.array(s) * x).mean()) for s in itertools.product([1, -1], repeat=len(x))])
    return float((sims >= obs - 1e-12).mean())


rows = []
for g, d in [("All 17 events", ev)] + list(ev.groupby("group")):
    x = d["mean_car"].to_numpy()
    n = len(x)
    t = stats.ttest_1samp(x, 0) if n > 1 else None
    sd = x.std(ddof=1) if n > 1 else np.nan
    half = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n) if n > 1 else np.nan
    rows.append({"group": g, "events": n, "mean_car": x.mean(), "ci_lo": x.mean() - half, "ci_hi": x.mean() + half,
                 "t": t.statistic if t else np.nan, "p_ttest": t.pvalue if t else np.nan, "p_signflip": flip_p(x) if n > 1 else np.nan,
                 "share_positive": (x > 0).mean()})
by_group = pd.DataFrame(rows)
by_group.to_csv(TABLES / "stock_tests_by_group.csv", index=False)

# SRE decisions: does the reaction follow the grant rate?
s = ev[ev["group"] == "SRE decisions"].sort_values("event_date").reset_index(drop=True)
x, y = s["grant_rate"].to_numpy(), s["mean_car"].to_numpy()
slope = np.polyfit(x, y, 1)[0]
perm = np.array([np.polyfit(x[list(o)], y, 1)[0] for o in itertools.permutations(range(len(x)))])
sp = stats.spearmanr(x, y)
res = pd.DataFrame([{"events": len(s), "slope_car_per_unit_grant_rate": slope, "pearson_r": np.corrcoef(x, y)[0, 1],
                     "spearman_rho": sp.statistic, "p_permutation": float((np.abs(perm) >= abs(slope) - 1e-12).mean()),
                     "mean_car_denial_era": s.loc[s.era == "denial", "mean_car"].mean(), "mean_car_lenient_era": s.loc[s.era == "lenient", "mean_car"].mean()}])
res.to_csv(TABLES / "stock_sre_grant_rate.csv", index=False)

print(by_group.round(4).to_string(index=False)); print(); print(res.round(4).T.to_string(header=False))
