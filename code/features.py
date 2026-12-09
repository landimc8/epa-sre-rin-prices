"""
Feature construction shared by the analysis scripts (04 to 07).

Reads the weekly panel written by 02_build_weekly.py and adds the policy-event flags, the "weeks since the last
policy action" features and the lagged market controls. No data file is changed: everything is computed on the fly.

Origin: drafted with Claude (Anthropic) from the first-look notebook (00_proposal_conversation.ipynb); reviewed by the author.
"""
import numpy as np
import pandas as pd
from helpers import PROCESSED, RAW

SEED = 0
D6_START = "2013-01-01"     # D6 trades at $0.01 to $0.03 before late 2012, so its log changes are not meaningful

POLICY_FLAGS = ["ev_volumes", "ev_pathway", "ev_other_reg", "ev_any_lag1"]
POLICY_RECENCY = ["log_wks_volumes", "log_wks_pathway", "log_wks_any"]
LEAD_FLAGS = ["ev_fr_lead1"]   # robustness only: Federal Register event published NEXT week; not a forecasting feature


def load_panel():
    df = pd.read_csv(PROCESSED / "weekly_panel.csv", parse_dates=["week"])
    return add_features(df)


def add_features(df):
    df = df.copy()
    # Three event groups. Volume rules and pathways have enough events of their own; the smaller kinds are pooled.
    df["ev_volumes"] = (df["fr_n_volumes"] > 0).astype(int)
    df["ev_pathway"] = (df["fr_n_pathway"] > 0).astype(int)
    other = df[["fr_n_program_rule", "fr_n_sre", "fr_n_waiver", "fr_n_litigation", "fr_n_compliance_deadline"]].sum(axis=1) > 0
    df["ev_other_reg"] = (other | (df["decision_week"] == 1) | (df["other_event_week"] == 1)).astype(int)
    df["ev_any"] = df[["ev_volumes", "ev_pathway", "ev_other_reg"]].max(axis=1)
    df["ev_any_lag1"] = df["ev_any"].shift(1).fillna(0).astype(int)   # news late in a week shows up in the next week's price
    # Federal Register documents are dated by publication day, which can be later than EPA's own announcement,
    # so the price may have moved the week before. Flag the week before a publication (robustness check only).
    fr_other = df[["fr_n_program_rule", "fr_n_sre", "fr_n_waiver", "fr_n_litigation", "fr_n_compliance_deadline"]].sum(axis=1) > 0
    df["ev_fr_any"] = ((df["ev_volumes"] == 1) | (df["ev_pathway"] == 1) | fr_other).astype(int)
    df["ev_fr_lead1"] = df["ev_fr_any"].shift(-1).fillna(0).astype(int)
    for k in ["volumes", "pathway", "any"]:
        df[f"log_wks_{k}"] = np.log1p(df[f"fr_wks_since_{k}"].clip(upper=26))
    # market controls (lagged where they would otherwise use information from the same week)
    for c in ["d4", "d6"]:
        df[f"log_{c}_lag"] = np.log(df[f"{c}_lag1"])
        df[f"{c}_abs_prev"] = df[f"{c}_abs_logret"].shift(1)
    df["diesel_abs"] = df["diesel_logret"].abs()
    df["soy_abs"] = df["soy_oil_logret"].abs()
    df["year"] = df["week"].dt.year
    df["era"] = np.where(df["post_aug2025"] == 1, "lenient (Aug 2025 on)", "denial / no SRE decisions")
    return df


def market_features(series="d4"):
    return ["diesel_abs", "soy_abs", f"log_{series}_lag", f"{series}_volume_rel_lag1", f"{series}_abs_prev", "year_start"]


def block_ci(y, p_list, stat, block=8, draws=1000, seed=SEED):
    """95% interval of stat(y, *p_list) from resampling blocks of adjacent weeks (weeks next to each other are alike)."""
    rng = np.random.default_rng(seed)
    n = len(y)
    out = []
    for _ in range(draws):
        starts = rng.integers(0, n - block + 1, size=int(np.ceil(n / block)))
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:n]
        if y[idx].min() == y[idx].max():
            continue
        out.append(stat(y[idx], *[p[idx] for p in p_list]))
    return np.percentile(out, [2.5, 97.5])