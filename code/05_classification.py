"""
Stage 5: can a model tell the large-move D4 weeks, and do policy features add anything beyond market conditions?

Target: large-move week = absolute weekly D4 log change in the top decile. The cut-off is set on the TRAINING weeks only.
Features: market only (diesel and soybean oil moves, D4 level, relative volume, last week's move, New Year week)
          versus market + policy (event flags, weeks since the last policy action).
Models:   logistic regression, decision tree, random forest, gradient boosting (class-balanced).
Designs:  (1) fixed split, oldest 70% train / newest 30% test; (2) rolling origin, train before each year from 2014 and test on that year.

Writes: tables/classification_fixed_split.csv, classification_rolling_origin.csv, classification_policy_gain.csv,
        classification_importance.csv, classification_split_summary.csv, classification_roc_fixed_split.csv

Origin: drafted with Claude (Anthropic) from the first-look notebook; reviewed by the author
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, balanced_accuracy_score, roc_auc_score, roc_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.class_weight import compute_sample_weight
from features import SEED, POLICY_FLAGS, POLICY_RECENCY, block_ci, load_panel, market_features
from code.helpers import ROOT

TABLES = ROOT / "tables"
TABLES.mkdir(exist_ok=True)
df = load_panel()
MARKET = market_features("d4")
POLICY = MARKET + POLICY_FLAGS + POLICY_RECENCY

c = df.dropna(subset=POLICY + ["d4_abs_logret"]).reset_index(drop=True)
k = int(len(c) * 0.70)
cut = c["d4_abs_logret"].iloc[:k].quantile(0.90)                # training weeks only: no look-ahead
c["big_move"] = (c["d4_abs_logret"] >= cut).astype(int)
train, test = c.iloc[:k], c.iloc[k:]


class Boost:
    """Gradient boosting with balanced sample weights (it has no class_weight option)."""
    def __init__(self):
        self.m = GradientBoostingClassifier(n_estimators=150, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=SEED)
    def fit(self, X, y):
        self.m.fit(X, y, sample_weight=compute_sample_weight("balanced", y)); return self
    def predict_proba(self, X): return self.m.predict_proba(X)
    def predict(self, X): return self.m.predict(X)


MODELS = {
    "Logistic regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced")),
    "Decision tree": lambda: DecisionTreeClassifier(max_depth=3, min_samples_leaf=10, class_weight="balanced", random_state=SEED),
    "Random forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=5, class_weight="balanced", random_state=SEED, n_jobs=1),
    "Gradient boosting": lambda: Boost(),
}
SETS = {"market only": MARKET, "market + policy": POLICY}

summary = pd.DataFrame([
    {"item": "weeks used (after 2011, all features available)", "value": len(c)},
    {"item": "training weeks", "value": len(train)}, {"item": "test weeks", "value": len(test)},
    {"item": "cut-off for a large move (abs log change, training weeks)", "value": round(cut, 4)},
    {"item": "large-move weeks, training", "value": int(train.big_move.sum())}, {"item": "large-move weeks, test", "value": int(test.big_move.sum())},
    {"item": "share of large-move weeks, test", "value": round(test.big_move.mean(), 3)},
    {"item": "training ends", "value": str(train.week.iloc[-1].date())}, {"item": "test starts", "value": str(test.week.iloc[0].date())},
])
summary.to_csv(TABLES / "classification_split_summary.csv", index=False)

# ---- (1) fixed split
y = test["big_move"].to_numpy()
preds, rows, roc_rows = {}, [], []
for mname, mk in MODELS.items():
    for sname, cols in SETS.items():
        m = mk().fit(train[cols], train["big_move"])
        p = m.predict_proba(test[cols])[:, 1]
        preds[(mname, sname)] = p
        lo, hi = block_ci(y, [p], roc_auc_score)
        rows.append({"model": mname, "features": sname, "auc": roc_auc_score(y, p), "auc_lo": lo, "auc_hi": hi,
                     "avg_precision": average_precision_score(y, p), "balanced_accuracy": balanced_accuracy_score(y, m.predict(test[cols])),
                     "baseline_precision": y.mean()})
        fpr, tpr, _ = roc_curve(y, p)
        roc_rows += [{"model": mname, "features": sname, "fpr": a, "tpr": b} for a, b in zip(fpr, tpr)]
fixed = pd.DataFrame(rows)
fixed.to_csv(TABLES / "classification_fixed_split.csv", index=False)
pd.DataFrame(roc_rows).to_csv(TABLES / "classification_roc_fixed_split.csv", index=False)

# ---- (2) rolling origin
rolling, gain_rows = [], []
for mname, mk in MODELS.items():
    ys, q0, q1 = [], [], []
    for year in range(2014, int(c["week"].dt.year.max()) + 1):
        tr, te = c[c["week"] < f"{year}-01-01"], c[c["week"].dt.year == year]
        if len(te) == 0:
            continue
        cutoff = tr["d4_abs_logret"].quantile(0.90)
        ytr, yte = (tr["d4_abs_logret"] >= cutoff).astype(int), (te["d4_abs_logret"] >= cutoff).astype(int)
        q0.append(mk().fit(tr[MARKET], ytr).predict_proba(te[MARKET])[:, 1])
        q1.append(mk().fit(tr[POLICY], ytr).predict_proba(te[POLICY])[:, 1])
        ys.append(yte.to_numpy())
    yy, q0, q1 = np.concatenate(ys), np.concatenate(q0), np.concatenate(q1)
    for sname, q in [("market only", q0), ("market + policy", q1)]:
        lo, hi = block_ci(yy, [q], roc_auc_score)
        rolling.append({"model": mname, "features": sname, "test_weeks": len(yy), "large_move_weeks": int(yy.sum()),
                        "auc": roc_auc_score(yy, q), "auc_lo": lo, "auc_hi": hi})
    g = lambda y_, a, b: roc_auc_score(y_, b) - roc_auc_score(y_, a)
    lo, hi = block_ci(yy, [q0, q1], g)
    gain_rows.append({"design": "rolling origin", "model": mname, "auc_gain_from_policy": g(yy, q0, q1), "ci_lo": lo, "ci_hi": hi})
    lo, hi = block_ci(y, [preds[(mname, "market only")], preds[(mname, "market + policy")]], g)
    gain_rows.append({"design": "fixed split", "model": mname, "auc_gain_from_policy": g(y, preds[(mname, "market only")], preds[(mname, "market + policy")]),
                      "ci_lo": lo, "ci_hi": hi})
pd.DataFrame(rolling).to_csv(TABLES / "classification_rolling_origin.csv", index=False)
gain = pd.DataFrame(gain_rows)
gain.to_csv(TABLES / "classification_policy_gain.csv", index=False)

# ---- what does the forest rely on?
rf = MODELS["Random forest"]().fit(train[POLICY], train["big_move"])
pd.DataFrame({"feature": POLICY, "importance": rf.feature_importances_}).sort_values("importance", ascending=False).to_csv(
    TABLES / "classification_importance.csv", index=False)

print(summary.to_string(index=False))
print("\nFixed split:"); print(fixed.round(3).to_string(index=False))
print("\nRolling origin:"); print(pd.DataFrame(rolling).round(3).to_string(index=False))
print("\nAUC gain from policy features:"); print(gain.round(3).to_string(index=False))
