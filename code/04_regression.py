"""
Stage 4: weekly regressions of D4 and D6 price changes on policy events and on SRE decisions.

Reads:  data/processed/weekly_panel.csv (through features.py)
Writes: tables/reg_policy_size_of_moves.csv    size of the weekly move (absolute log change) on event flags, D4 and D6
        tables/reg_policy_size_with_lead.csv   same, plus a flag for the week before a Federal Register publication (robustness)
        tables/reg_sre_decision_weeks.csv      signed weekly change on decision week, grant rate and era, D4 and D6
        tables/reg_sre_randomisation.csv       permutation test of the grant-rate coefficient over the 7 decisions
        tables/sre_batches_descriptive.csv     the 7 SRE batches: era, grant rate, D4 and D6 move around the decision

All standard errors are Newey-West (HAC, 4 lags), because weekly price changes are autocorrelated.

Origin: drafted with Claude (Anthropic); reviewed by the author.
"""
import itertools
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from features import load_panel, POLICY_FLAGS, LEAD_FLAGS, D6_START, market_features
from helpers import ROOT

TABLES = ROOT / "tables"
TABLES.mkdir(exist_ok=True)
df = load_panel()
SERIES = {"D4": dict(key="d4", start=None), "D6": dict(key="d6", start=D6_START)}


def sample(key, start):
    d = df if start is None else df[df["week"] >= start]
    return d


def tidy(model_name, res, terms):
    ci = res.conf_int().loc[terms]
    return pd.DataFrame({"model": model_name, "term": terms, "coef": res.params[terms].values, "se": res.bse[terms].values,
                         "p": res.pvalues[terms].values, "ci_lo": ci[0].values, "ci_hi": ci[1].values,
                         "n": int(res.nobs), "r2": res.rsquared})


# ---- A. Does policy news change the SIZE of the weekly move? (signed effects would cancel: a grant and a volume increase push opposite ways)
rows = []
for name, s in SERIES.items():
    k = s["key"]
    controls = ["diesel_abs", "soy_abs", f"{k}_abs_prev", f"{k}_volume_rel_lag1", "year_start"]
    d = sample(k, s["start"]).dropna(subset=[f"{k}_abs_logret"] + controls + POLICY_FLAGS)
    res = smf.ols(f"{k}_abs_logret ~ " + " + ".join(controls + POLICY_FLAGS) + " + C(year)", data=d).fit(
        cov_type="HAC", cov_kwds={"maxlags": 4})
    rows.append(tidy(f"{name}: size of weekly move", res, POLICY_FLAGS + controls))
a = pd.concat(rows)
a.to_csv(TABLES / "reg_policy_size_of_moves.csv", index=False)

# ---- A2. Robustness (Anna's comment 2): same regression, plus a flag for the week BEFORE a Federal Register publication,
#          in case the price moved before the publication date. Not a forecast: next week's publication is not known in advance.
rows = []
for name, s in SERIES.items():
    k = s["key"]
    controls = ["diesel_abs", "soy_abs", f"{k}_abs_prev", f"{k}_volume_rel_lag1", "year_start"]
    flags = POLICY_FLAGS + LEAD_FLAGS
    d = sample(k, s["start"]).dropna(subset=[f"{k}_abs_logret"] + controls + flags)
    res = smf.ols(f"{k}_abs_logret ~ " + " + ".join(controls + flags) + " + C(year)", data=d).fit(
        cov_type="HAC", cov_kwds={"maxlags": 4})
    rows.append(tidy(f"{name}: size of weekly move + week before", res, flags + controls))
a2 = pd.concat(rows)
a2.to_csv(TABLES / "reg_policy_size_with_lead.csv", index=False)

# ---- B. Direction of the move around SRE decisions: decision week, grant rate (0 outside decision weeks) and era
rows = []
prep = {}
for name, s in SERIES.items():
    k = s["key"]
    base = ["diesel_logret", "soy_oil_logret", f"log_{k}_lag", f"{k}_volume_rel_lag1", "year_start"]
    terms = ["decision_week", "decision_next_week", "grant_rate", "post_aug2025"]
    d = sample(k, s["start"]).dropna(subset=[f"{k}_logret"] + base + terms).reset_index(drop=True)
    res = smf.ols(f"{k}_logret ~ " + " + ".join(base + terms), data=d).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
    rows.append(tidy(f"{name}: signed weekly change", res, terms + base))
    prep[name] = (d, base, terms, res)
b = pd.concat(rows)
b.to_csv(TABLES / "reg_sre_decision_weeks.csv", index=False)

# ---- C. Randomisation test for the grant-rate coefficient. With 7 decisions, the usual p-value leans on a large-sample
#         approximation. Instead: give the 7 grant rates to the 7 decision weeks in every possible order (7! = 5,040) and see how
#         often the coefficient is as extreme as the real one. Decision-week, era and control columns stay as they are.
rows = []
for name, (d, base, terms, res) in prep.items():
    k = SERIES[name]["key"]
    dec_idx = d.index[d["decision_week"] == 1].to_numpy()
    rates = d.loc[dec_idx, "grant_rate"].to_numpy()
    Z = d[base + ["decision_week", "decision_next_week", "post_aug2025"]].to_numpy(float)
    Z = np.column_stack([np.ones(len(d)), Z])
    y = d[f"{k}_logret"].to_numpy(float)
    P = Z @ np.linalg.pinv(Z.T @ Z) @ Z.T
    ry = y - P @ y

    def coef(g):
        rg = g - P @ g
        return (rg @ ry) / (rg @ rg)

    g0 = np.zeros(len(d)); g0[dec_idx] = rates
    obs = coef(g0)
    perm = []
    for order in itertools.permutations(range(len(rates))):
        g = np.zeros(len(d)); g[dec_idx] = rates[list(order)]
        perm.append(coef(g))
    perm = np.array(perm)
    rows.append({"series": name, "decision_weeks": len(dec_idx), "orderings": len(perm), "grant_rate_coef": obs,
                 "p_hac": res.pvalues["grant_rate"], "p_randomisation": float((np.abs(perm) >= abs(obs) - 1e-12).mean())})
pd.DataFrame(rows).to_csv(TABLES / "reg_sre_randomisation.csv", index=False)

# ---- D. The 7 batches, one row each (descriptive only: 7 points cannot support a prediction)
sre = pd.read_csv(ROOT / "data" / "raw" / "sre_decisions.csv", parse_dates=["announcement_date"])
batches = []
for _, r in sre.iterrows():
    w = df.index[(df["batch"] == r["batch"])]
    if len(w) == 0:
        continue
    i = w[0]
    out = {"batch": r["batch"], "announcement_date": r["announcement_date"].date(), "era": r["era"], "grant_rate": df.loc[i, "grant_rate"],
           "full": r["full"], "partial": r["partial"], "denied": r["denied"], "ineligible": r["ineligible"]}
    for s in ["d4", "d6"]:
        out[f"{s}_chg_week0"] = df.loc[i, f"{s}_logret"]
        out[f"{s}_chg_week1"] = df.loc[i + 1, f"{s}_logret"] if i + 1 < len(df) else np.nan
        out[f"{s}_chg_weeks0_1"] = out[f"{s}_chg_week0"] + out[f"{s}_chg_week1"]
    batches.append(out)
pd.DataFrame(batches).to_csv(TABLES / "sre_batches_descriptive.csv", index=False)

print("A. size of weekly move (HAC):")
print(a[a.term.isin(POLICY_FLAGS)][["model", "term", "coef", "se", "p", "n"]].round(4).to_string(index=False))
print("\nA2. size of weekly move, with the week-before flag (HAC):")
print(a2[a2.term.isin(POLICY_FLAGS + LEAD_FLAGS)][["model", "term", "coef", "se", "p", "n"]].round(4).to_string(index=False))
print("\nB. SRE decision weeks (HAC):")
print(b[b.term.isin(["decision_week", "decision_next_week", "grant_rate", "post_aug2025"])][["model", "term", "coef", "se", "p", "n"]].round(4).to_string(index=False))
print("\nC. randomisation:"); print(pd.DataFrame(rows).round(4).to_string(index=False))