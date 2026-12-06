"""
Stage 7: the figures for the report, written to figures/ as PNG (300 dpi). Every number comes from the tables written by scripts 04 to 06,
or from the weekly panel, so re-running 02 to 06 and then this script rebuilds all figures.

Origin: drafted with Claude (Anthropic); reviewed by the author
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from features import load_panel
from code.helpers import ROOT, RAW

FIG, TAB = ROOT / "figures", ROOT / "tables"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25,
                     "figure.dpi": 120, "savefig.dpi": 300, "savefig.bbox": "tight", "axes.titlesize": 11, "axes.titleweight": "bold"})
BLUE, ORANGE, GREY, RED, GREEN = "#1f5fa8", "#e07b00", "#8a8a8a", "#c0392b", "#2e8b57"
df = load_panel()
sre = pd.read_csv(RAW / "sre_decisions.csv", parse_dates=["announcement_date"])
oth = pd.read_csv(RAW / "other_rfs_events.csv", parse_dates=["announce_date"])
short = {"denial_apr2022": "Apr 2022", "denial_jun2022": "Jun 2022", "denial_jul2023": "Jul 2023", "lenient_aug2025": "Aug 2025",
         "lenient_nov2025": "Nov 2025", "lenient_aug2026a": "3 Aug 2026", "lenient_aug2026b": "31 Aug 2026"}


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print("wrote", name)


# ---- Fig 1: prices and policy events
fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(df["week"], df["d4"], color=BLUE, lw=1.4, label="D4 RIN (biomass-based diesel)")
ax.plot(df["week"], df["d6"], color=ORANGE, lw=1.2, label="D6 RIN (renewable fuel)")
for i, d in enumerate(sre["announcement_date"]):
    ax.axvline(d, color=RED, ls="--", lw=1, label="SRE decision batch" if i == 0 else None)
for i, d in enumerate(oth["announce_date"]):
    ax.axvline(d, color=GREY, ls=":", lw=1, label="Other hand-dated policy news" if i == 0 else None)
ax.set_ylabel("Weekly price ($ per RIN)"); ax.set_xlim(df["week"].min(), df["week"].max())
ax.set_title("D4 and D6 RIN prices with policy events, 2010 to 2026")
ax.legend(loc="upper left", fontsize=8, frameon=False)
save(fig, "fig1_rin_prices_with_policy_events.png")

# ---- Fig 2: D4 around the 7 SRE decisions
rows = []
for _, r in sre.iterrows():
    i = df.index[df["batch"] == r["batch"]][0]
    base = np.log(df["d4"].iloc[i - 1])
    for k in range(-4, 5):
        if 0 <= i + k < len(df):
            rows.append({"batch": r["batch"], "k": k, "cum": np.log(df["d4"].iloc[i + k]) - base, "era": r["era"], "grant": df["grant_rate"].iloc[i]})
ev = pd.DataFrame(rows)
fig, ax = plt.subplots(figsize=(7, 4.2))
for b, g in ev.groupby("batch"):
    col = BLUE if g["era"].iloc[0] == "denial" else ORANGE
    ax.plot(g["k"], g["cum"] * 100, color=col, lw=1, alpha=0.55)
for era, col, lab in [("denial", BLUE, "Average, 3 denial-era batches"), ("lenient", ORANGE, "Average, 4 lenient-era batches")]:
    m = ev[ev["era"] == era].groupby("k")["cum"].mean() * 100
    ax.plot(m.index, m.values, color=col, lw=3, label=lab)
ax.axvline(0, color=RED, ls="--", lw=1); ax.axhline(0, color="black", lw=0.6)
ax.set_xlim(-4, 4.1); ax.set_xlabel("Weeks before and after the decision week (0 = week of the decision; thin lines = single batches)")
ax.set_ylabel("D4 price change since week -1 (%, log)")
ax.set_title("D4 around the seven SRE decision batches"); ax.legend(fontsize=8, frameon=False, loc="upper left")
save(fig, "fig2_d4_price_around_sre_decisions.png")

# ---- Fig 3: large-move weeks by year
cls = pd.read_csv(TAB / "classification_split_summary.csv").set_index("item")["value"]
cut = float(cls["cut-off for a large move (abs log change, training weeks)"])
d = df.dropna(subset=["d4_abs_logret"]).copy()
d["big"] = d["d4_abs_logret"] >= cut
by = d.groupby("year")["big"].sum()
fig, ax = plt.subplots(figsize=(7.5, 3.6))
cols = [BLUE if y < 2022 else ORANGE for y in by.index]
ax.bar(by.index, by.values, color=cols)
ax.set_ylabel("Large-move weeks"); ax.set_xticks(by.index); ax.set_xticklabels(by.index, rotation=60, fontsize=8)
ax.set_title(f"Large D4 weekly moves (|change| above {100 * (np.exp(cut) - 1):.0f}%) by year")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=BLUE, label="Training period (to Jan 2022)"), Patch(color=ORANGE, label="Test period (from Jan 2022)")], frameon=False, fontsize=8)
save(fig, "fig3_large_d4_move_weeks_by_year.png")

# ---- Fig 4: policy effects on the size of the weekly move
a = pd.read_csv(TAB / "reg_policy_size_of_moves.csv")
flags = {"ev_volumes": "Volume rule (Federal Register)", "ev_pathway": "Pathway approval", "ev_other_reg": "Other EPA / SRE / court / hand-dated",
         "ev_any_lag1": "Any policy event, previous week"}
fig, ax = plt.subplots(figsize=(7.5, 3.8))
for j, (m, col, off) in enumerate([("D4: size of weekly move", BLUE, -0.12), ("D6: size of weekly move", ORANGE, 0.12)]):
    s = a[a["model"] == m].set_index("term").loc[list(flags)]
    y = np.arange(len(flags)) + off
    ax.errorbar(s["coef"] * 100, y, xerr=[(s["coef"] - s["ci_lo"]) * 100, (s["ci_hi"] - s["coef"]) * 100], fmt="o", color=col, capsize=3,
                label=m.split(":")[0] + f" (n = {int(s['n'].iloc[0])} weeks)")
ax.axvline(0, color="black", lw=0.8); ax.set_yticks(range(len(flags))); ax.set_yticklabels(flags.values()); ax.invert_yaxis()
ax.set_xlabel("Effect on the size of the weekly price move (percentage points), with 95% interval")
ax.set_title("Policy events and the size of weekly RIN moves"); ax.legend(frameon=False, fontsize=8)
save(fig, "fig4_policy_event_effects_on_move_size.png")

# ---- Fig 5: classifier comparison
fx = pd.read_csv(TAB / "classification_fixed_split.csv"); gn = pd.read_csv(TAB / "classification_policy_gain.csv")
fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.3), gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.5})
ax = axs[0]; models = list(fx["model"].unique()); x = np.arange(len(models))
for j, (f, col) in enumerate([("market only", GREY), ("market + policy", BLUE)]):
    s = fx[fx["features"] == f].set_index("model").loc[models]
    ax.bar(x + (j - 0.5) * 0.38, s["auc"], 0.36, color=col, label=f, yerr=[s["auc"] - s["auc_lo"], s["auc_hi"] - s["auc"]], capsize=2, error_kw={"lw": 0.8})
ax.axhline(0.5, color="black", ls=":", lw=1); ax.text(-0.45, 0.505, "guessing (AUC 0.5)", fontsize=7, ha="left", va="bottom")
ax.set_xticks(x); ax.set_xticklabels([m.replace(" ", "\n") for m in models], fontsize=8); ax.set_ylim(0.45, 1.0)
ax.set_ylabel("Test AUC (95% block-bootstrap interval)"); ax.set_title("(a) Fixed split: test AUC"); ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
ax = axs[1]
for j, (dsg, col, mk) in enumerate([("fixed split", BLUE, "o"), ("rolling origin", ORANGE, "s")]):
    s = gn[gn["design"] == dsg].set_index("model").loc[models]
    ax.errorbar(s["auc_gain_from_policy"], np.arange(4) + (j - 0.5) * 0.25, xerr=[s["auc_gain_from_policy"] - s["ci_lo"], s["ci_hi"] - s["auc_gain_from_policy"]],
                fmt=mk, color=col, capsize=3, label=dsg)
ax.axvline(0, color="black", lw=0.8); ax.set_yticks(range(4)); ax.set_yticklabels(models, fontsize=8); ax.invert_yaxis()
ax.set_xlabel("AUC gain from adding policy features"); ax.set_title("(b) Gain from policy features"); ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
save(fig, "fig5_classifier_auc_market_vs_policy.png")

# ---- Fig 6: ROC curves
roc = pd.read_csv(TAB / "classification_roc_fixed_split.csv")
fig, axs = plt.subplots(1, 4, figsize=(12, 3.2), sharey=True)
for ax, m in zip(axs, models):
    for f, col in [("market only", GREY), ("market + policy", BLUE)]:
        s = roc[(roc["model"] == m) & (roc["features"] == f)]
        ax.plot(s["fpr"], s["tpr"], color=col, lw=1.6, label=f)
    ax.plot([0, 1], [0, 1], color="black", ls=":", lw=0.8); ax.set_title(m, fontsize=9); ax.set_xlabel("False positive rate")
axs[0].set_ylabel("True positive rate"); axs[0].legend(frameon=False, fontsize=7, loc="lower right")
save(fig, "fig6_roc_curves_fixed_split.png")

# ---- Fig 7: stock reactions by event group
ev = pd.read_csv(TAB / "stock_events.csv", parse_dates=["event_date"]); bg = pd.read_csv(TAB / "stock_tests_by_group.csv")
order = ["SRE decisions", "RFS volume actions", "45Z / tax", "Court and compliance"]
fig, ax = plt.subplots(figsize=(7.5, 4))
for i, g in enumerate(order):
    s = ev[ev["group"] == g]; r = bg[bg["group"] == g].iloc[0]
    ax.scatter(s["mean_car"] * 100, np.full(len(s), i) + np.linspace(-0.12, 0.12, len(s)), color=GREY, s=28, zorder=3)
    ax.errorbar(r["mean_car"] * 100, i, xerr=[[(r["mean_car"] - r["ci_lo"]) * 100], [(r["ci_hi"] - r["mean_car"]) * 100]], fmt="D", color=BLUE, capsize=4, zorder=4,
                label="Group mean, 95% interval" if i == 0 else None)
ax.set_yticks(range(len(order))); ax.set_yticklabels([f"{g} (n = {int(bg[bg.group == g].events.iloc[0])})" for g in order]); ax.invert_yaxis()
ax.axvline(0, color="black", lw=0.8); ax.set_xlabel("Average market-adjusted stock return over the announcement day and the next day (%)")
ax.set_title("Refiner and biofuel stocks around policy news: each event counted once")
ax.scatter([], [], color=GREY, s=28, label="One event (average of 18 stocks)"); ax.legend(frameon=False, fontsize=8, loc="lower right")
save(fig, "fig7_stock_reaction_by_event_group.png")

# ---- Fig 8: grant rate versus reaction
b = pd.read_csv(TAB / "sre_batches_descriptive.csv"); sr = pd.read_csv(TAB / "stock_events.csv"); sr = sr[sr["group"] == "SRE decisions"]
rnd = pd.read_csv(TAB / "reg_sre_randomisation.csv").set_index("series")
fig, axs = plt.subplots(1, 2, figsize=(10, 4))
ax = axs[0]
for _, r in b.iterrows():
    col = BLUE if r["era"] == "denial" else ORANGE
    ax.scatter(r["grant_rate"], r["d4_chg_week0"] * 100, color=col, s=45, zorder=3); ax.annotate(short[r["batch"]], (r["grant_rate"], r["d4_chg_week0"] * 100), fontsize=7, xytext=(4, -10) if r["batch"] == "denial_jul2023" else (4, 4), textcoords="offset points")
# Panel (a) shows the week-0 change, which is the series the randomisation test uses (reg_sre_randomisation.csv), so the
# data, the dashed plain fit and the printed numbers all refer to the same quantity.
c = np.polyfit(b["grant_rate"], b["d4_chg_week0"] * 100, 1); xs = np.linspace(0, 0.8, 20); ax.plot(xs, np.polyval(c, xs), color="black", ls="--", lw=1)
ax.axhline(0, color="black", lw=0.6); ax.set_xlabel("Grant rate of the batch"); ax.set_ylabel("D4 change in the decision week (%)")
ax.set_title("(a) D4 price reaction"); ax.text(0.30, 0.97, f"dashed: plain fit ({c[0]:+.1f}% per unit)\nregression coefficient with controls {rnd.loc['D4', 'grant_rate_coef']:+.3f}\nrandomization p = {rnd.loc['D4', 'p_randomisation']:.2f}\n(7 batches: description only)", transform=ax.transAxes, fontsize=7, ha="left", va="top")
ax = axs[1]
for _, r in sr.iterrows():
    col = BLUE if r["era"] == "denial" else ORANGE
    ax.scatter(r["grant_rate"], r["mean_car"] * 100, color=col, s=45, zorder=3); ax.annotate(short[r["label"]], (r["grant_rate"], r["mean_car"] * 100), fontsize=7, xytext=(4, -10) if r["label"] == "denial_jul2023" else (4, 4), textcoords="offset points")
st = pd.read_csv(TAB / "stock_sre_grant_rate.csv").iloc[0]
c = np.polyfit(sr["grant_rate"], sr["mean_car"] * 100, 1); ax.plot(xs, np.polyval(c, xs), color="black", ls="--", lw=1)
ax.axhline(0, color="black", lw=0.6); ax.set_xlabel("Grant rate of the batch"); ax.set_ylabel("Average stock return, 2 days (%)")
ax.set_title("(b) Refiner and biofuel stocks"); ax.text(0.02, 0.03, f"permutation p = {st['p_permutation']:.2f}", transform=ax.transAxes, fontsize=7.5)
from matplotlib.lines import Line2D
axs[0].legend(handles=[Line2D([], [], marker="o", color="w", markerfacecolor=BLUE, label="Denial era"), Line2D([], [], marker="o", color="w", markerfacecolor=ORANGE, label="Lenient era")], frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0.0, 0.05))
fig.suptitle("Does the reaction follow the batch's grant rate?", fontweight="bold", y=1.02)
save(fig, "fig8_grant_rate_vs_price_and_stock_reaction.png")

# ---- Fig 9 (appendix): random forest importance
imp = pd.read_csv(TAB / "classification_importance.csv").sort_values("importance")
names = {"d4_abs_prev": "Last week's D4 move (size)", "log_d4_lag": "D4 price level (log)", "d4_volume_rel_lag1": "Trading volume vs usual (last week)",
         "soy_abs": "Soybean oil move (size)", "diesel_abs": "Diesel move (size)", "year_start": "New Year week", "ev_volumes": "Volume-rule week",
         "ev_pathway": "Pathway week", "ev_other_reg": "Other policy week", "ev_any_lag1": "Policy event, previous week",
         "log_wks_volumes": "Weeks since a volume rule", "log_wks_pathway": "Weeks since a pathway action", "log_wks_any": "Weeks since any policy action"}
fig, ax = plt.subplots(figsize=(7, 4.2))
ax.barh([names[f] for f in imp["feature"]], imp["importance"], color=[BLUE if f in names and not f.startswith(("ev_", "log_wks")) else ORANGE for f in imp["feature"]])
ax.set_xlabel("Random forest importance (training period)"); ax.set_title("What the random forest relies on")
ax.legend(handles=[Patch(color=BLUE, label="Market feature"), Patch(color=ORANGE, label="Policy feature")], frameon=False, fontsize=8, loc="lower right")
save(fig, "fig9_random_forest_feature_importance.png")
