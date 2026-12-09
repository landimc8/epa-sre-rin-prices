# Do EPA policy news, including small-refinery exemption decisions, move RIN prices?

ADA 2026 individual project, HEC Lausanne. Author: Zildete Landim Crausaz. Weekly D4 and D6 RIN prices (July 2010 to September 2026, 847 weeks) are explained with diesel, soybean oil, trading volume and policy events: small-refinery exemption (SRE) decisions, hand-dated announcements and every EPA Renewable Fuel Standard document in the Federal Register. A regression and a classifier of large-move weeks test whether policy news adds anything beyond market conditions.

## Recording

Video walkthrough (about 15 minutes): [PASTE LINK HERE]

## How to run

Install the packages with `pip install -r requirements.txt`. Nothing beyond a normal laptop is needed, except internet access for steps 0 and 1 (downloads). Runs on a normal laptop and on the course Nuvolos workspace (1 vCPU, 4 GB): steps 2, 4, 5 and 7 take about one minute on both. Tested on Python 3.14 (macOS) and Python 3.12 (Nuvolos, Linux) with the pinned versions in `requirements.txt`. From the `code/` folder, in this order:

| step | script | what it does | needs internet |
|---|---|---|---|
| 0 | `fetch_fr_rfs_events.py` | downloads and labels the Federal Register documents (`--offline` re-labels the saved file) | yes |
| 1 | `01_get_data.py` | downloads soybean oil futures from Yahoo Finance and writes `soy_oil_daily.csv` to `data/raw/` (not stored in the repository, see Terms) | yes |
| 2 | `02_build_weekly.py` | builds `data/processed/weekly_panel.csv` (identical on a re-run) | no |
| 4 | `04_regression.py` | weekly D4 and D6 regressions (Newey-West), SRE decision weeks, randomisation test, the 7 batches, and the week-before check on the Federal Register dating | no |
| 5 | `05_classification.py` | large-move classifier: 4 models, market versus market + policy, fixed split and rolling origin | no |
| 7 | `07_figures.py` | the eight figures in `figures/` | no |

The step numbers 3 and 6 are not used: they belonged to an 18-stock event study that was removed after the teaching assistant's feedback (see "Changes after the feedback"). The other numbers were kept so that earlier references still match.

`features.py` holds the feature construction shared by steps 4, 5 and 7, and `helpers.py` the loaders. Steps 2, 4, 5 and 7 need only the files in `data/raw/`
(after step 1 has created the Yahoo file) and rebuild every table and figure in about a minute. Results were regenerated on a MacBook with Python 3.14. Logistic regression, decision tree and regressions reproduce exactly; random forest and gradient boosting can differ in the third decimal. On the Nuvolos Linux workspace the AUCs of these two models differ by up to about 0.004 from the macOS run, and no conclusion changes.
`00_proposal_conversation.ipynb` is the first look used for the proposal conversation; its numbers are superseded by `tables/`.

## Changes after the feedback

The teaching assistant approved the proposal with three comments and one request. What was done:

1. **Cut-off for a large move from the training weeks only.** Already the case: the 90th-percentile cut-off (0.1549 in log terms) is computed on the first 70% of the weeks, and in the rolling origin each year's cut-off uses only earlier weeks (`05_classification.py`). The descriptive counts use the same fixed cut-off. This is now stated in the paper.
2. **Date events by their first public release.** The 7 SRE batches and the 10 other announcements are dated by announcement day. The 131 Federal Register documents are dated by publication, which can follow the announcement. New check: a flag for the week before each Federal Register publication (`ev_fr_lead1` in `features.py`), added in `04_regression.py` and written to `tables/reg_policy_size_with_lead.csv`. It is not significant (D4 p = 0.51, D6 p = 0.20) and the other coefficients move by less than 0.002. It uses next week's publication, so it is a robustness check only and is not a feature of the classifiers.
3. **Lagged absolute D4 move in the baseline.** Already the case: the market-only features include last week's absolute D4 move (`d4_abs_prev`), so policy features must add information beyond recent volatility.
4. **The 18-stock check was dropped,** as it does not answer the question. The scripts `03_stock_reactions.py` and `06_stock_tests.py`, the stock and S&P 500 data, the stock tables and the two stock figures were removed. The project now has three results.

## Folders

| folder | content |
|---|---|
| `code/` | the scripts above, `helpers.py`, `features.py` |
| `data/raw/` | files as downloaded, plus the hand-made event lists |
| `data/processed/` | `weekly_panel.csv`, written by step 2 |
| `tables/` | result tables written by steps 4 and 5 (CSV) and `fr_label_spot_check.csv` |
| `figures/` | the eight report figures (PNG, 300 dpi) written by step 7 |

## Figures

| file | shows | written by |
|---|---|---|
| `fig1_rin_prices_with_policy_events` | D4 and D6 prices with the SRE batches and the hand-dated announcements | `07_figures.py` |
| `fig2_d4_price_around_sre_decisions` | D4 price change around each SRE batch | `07_figures.py` |
| `fig3_large_d4_move_weeks_by_year` | large-move weeks per year, training and test period | `07_figures.py` |
| `fig4_policy_event_effects_on_move_size` | effect of each policy flag on the size of the weekly move | `07_figures.py` from `reg_policy_size_of_moves.csv` |
| `fig5_classifier_auc_market_vs_policy` | test AUC with and without policy features; gain with intervals | `07_figures.py` from `classification_*.csv` |
| `fig6_roc_curves_fixed_split` | ROC curves of the four models | `07_figures.py` from `classification_roc_fixed_split.csv` |
| `fig7_grant_rate_vs_price` | D4 change in the decision week against the batch grant rate | `07_figures.py` from `sre_batches_descriptive.csv`, `reg_sre_randomisation.csv` |
| `fig8_random_forest_feature_importance` | random forest feature importance, training period | `07_figures.py` from `classification_importance.csv` |

Paper figure numbers: Fig. 1 = fig1, Fig. 2 = fig3, Fig. 3 = fig4, Fig. 4 = fig7, Fig. 5 = fig5; appendix Fig. 6 = fig2, Fig. 7 = fig6, Fig. 8 = fig8.

## Data (in `data/raw/`)

| file | source | how obtained | date |
|---|---|---|---|
| `epa_rin_prices.csv` | EPA, RIN Trades and Price Information, "RIN Price Table" | Export Table, no filters; Excel file converted to CSV | 21 Oct 2026 |
| `rin_volumes.csv` | same EPA dashboard, "RIN Transaction Volumes" | Export Table, no filters; converted to CSV | 21 Oct 2026 |
| `diesel.xls` | EIA, weekly New York Harbor ultra-low-sulfur diesel spot price, $/gal (series EER_EPD2DXL0_PF4_Y35NY_DPG), dated by Friday | "Download Series History" | 1 Oct 2026 |
| `soy_oil_daily.csv` | Yahoo Finance (front-month soybean oil futures ZL=F) | created by `01_get_data.py`; **not stored in the repository** | 5 Dec 2026 (last run) |
| `sre_decisions.csv` | EPA decision pages for each SRE batch | typed by hand, one row per batch, source link in each row | 21 Oct 2026 |
| `other_rfs_events.csv` | EPA, IRS, court opinions, law-firm and trade-press summaries | collected by hand, one source link per row | October 2026 |
| `fr_rfs_documents.csv` | Federal Register API (EPA documents on the RFS, 2010 to today) | `fetch_fr_rfs_events.py` | 25 Oct 2026 |

Terms: EPA, EIA, Federal Register, IRS and court documents are US government publications and can be redistributed. The Yahoo Finance data
come from the `yfinance` package, an open-source tool under the Apache-2.0 licence; the tool's own documentation says it uses Yahoo's public
APIs for research and educational purposes, that the Yahoo API is intended for personal use only, and that rights to the downloaded data are set
by Yahoo's terms of use. Those terms do not give the right to redistribute the data, so the Yahoo file (`soy_oil_daily.csv`) is listed in `.gitignore` and is not part of the public repository. Run `code/01_get_data.py` to
create it; steps 2, 4, 5 and 7 depend on it.

### The hand-dated events that were marked CONFIRM
* `tenth_circuit_rfa_2020` (24 Jan 2020): confirmed in the Tenth Circuit opinion (*Renewable Fuels Association v. EPA*, No. 18-9533, filed Friday 24 Jan 2020, reported late in the day); the source link now points to the opinion itself.
* `obbba_45z_extension` (4 Jul 2025): signing date confirmed; source link added.
* `irs_45z_proposed_regs`: **corrected from 4 Feb to 3 Feb 2026.** Treasury and the IRS released the proposed regulations on Tuesday 3 Feb;
  the Federal Register publication followed on 4 Feb. The announcement day is the right date.

## Design choices

* Weekly price = average over RIN vintages and QAP types, weighted by the separated RINs traded (EPA volume table). Using only the
  current vintage gives odd prints in the first weeks of January.
* Price changes are log changes. A large-move week is an absolute weekly D4 change in the top decile; the cut-off (0.155 in log terms,
  about 17%) is set on the training weeks only. In the rolling origin each year's cut-off uses only the earlier weeks.
* The market-only baseline contains last week's absolute D4 move, so policy features must add information beyond recent volatility.
* New Year weeks (the first four weeks of each year) get their own control, because the RIN vintage changes then.
* Grant rate of a batch = (full + 0.5 x partial) / (full + partial + denied); petitions found ineligible are left out of the denominator
  (for example 0.67 for the 3 Aug 2026 batch).
* D4 models use 820 weeks from 10 January 2011 (the controls need earlier weeks; the panel has 847 weeks); D6 models start in January 2013, because D6 traded at
  $0.01 to $0.03 before late 2012 and its log changes are not meaningful.
* All regression standard errors are Newey-West (HAC, 4 lags). With 7 decision weeks the grant-rate coefficient is also tested by a
  randomisation over all 5,040 orderings of the grant rates.
* Nothing was dropped from the raw tables: all 5,636 D4 and D6 price rows have a matching volume row, and none of the 847 weeks is missing a RIN price, a diesel value or a soybean oil value. The only weeks lost are structural: the first week has no previous week to take a change from, and the volume feature needs 26 earlier weeks, so 27 weeks drop out of the D4 models (847 - 27 = 820). Five of the 131 Federal Register documents in the model categories are dated outside the RIN weeks and are not counted in any week.
* Soybean oil is the front-month futures price (Yahoo, ZL=F) and diesel is the New York Harbor spot price.
* Federal Register documents are dated by publication, which can be days after the announcement. Categories come from the title (rules in
  `fetch_fr_rfs_events.py`): volumes, SRE, waiver, pathway, program rule, litigation and compliance deadline; administrative and off-topic documents are
  excluded. The SRE batches and the other hand-dated announcements use the announcement day. The week-before check (see "Changes after the feedback") tests whether the Federal Register dating matters.

## Main results (all in `tables/`; figures in `figures/`)

* **Large-move weeks.** 58 of 574 training weeks (to 2022-01-03) and 19 of 246 test weeks. In the test period most large moves fall in 2024 (`fig3_large_d4_move_weeks_by_year`). The chart counts weeks from July 2010; the models start on 10 January 2011, so 4 of the 81 large-move weeks are outside the 58 training positives. None of the 17 hand-dated event weeks is a large-move week, against 77 of the 803 other weeks (10%).
* **Policy events and the size of weekly moves** (`reg_policy_size_of_moves.csv`, `fig4_policy_event_effects_on_move_size`). None of the four event flags changes the size of
  the weekly D4 move (p from 0.61 to 0.84, n = 820) or D6 move (p from 0.09 to 0.85, n = 716; the smallest is pathway approvals, p = 0.09).
* **Week-before check** (`reg_policy_size_with_lead.csv`). Adding a flag for the week before each Federal Register publication gives D4 -0.0036 (p = 0.51) and D6 +0.0144 (p = 0.20). No flag becomes significant, and the other coefficients move by less than 0.002, so the publication dating does not drive the result.
* **SRE decisions and the grant rate** (`reg_sre_decision_weeks.csv`, `reg_sre_randomisation.csv`, `fig7_grant_rate_vs_price`). D4: grant-rate coefficient -0.054 (Newey-West
  p = 0.040) but randomisation p = 0.18 over the 5,040 orderings, so it is not robust with 7 decision weeks. D6: +0.033, p = 0.57
  (randomisation p = 0.78). The post-August-2025 indicator is positive for D4 (+0.022 a week, p = 0.0002) and D6 (+0.024, p = 0.013); it picks
  up the whole rising-price period since August 2025, not the effect of the decisions. fig7 shows the week-0 change that the test uses.
* **Classifier** (`classification_*.csv`, `fig5_classifier_auc_market_vs_policy`, `fig6_roc_curves_fixed_split`, `fig8_random_forest_feature_importance`). Market features alone give a test AUC of 0.77 to 0.88 across the four models (fixed split);
  adding policy features gives 0.79 to 0.88. AUC gain from policy features, fixed split: Logistic regression +0.001 [-0.015, +0.016]; Decision tree +0.016 [+0.003, +0.042]; Random forest -0.005 [-0.033, +0.025]; Gradient boosting -0.027 [-0.055, -0.006].
  Rolling origin (664 test weeks, 47 large moves): Logistic regression -0.025 [-0.062, -0.001]; Decision tree +0.017 [-0.028, +0.065]; Random forest -0.057 [-0.099, -0.024]; Gradient boosting -0.045 [-0.082, -0.008].
  Policy features do not help out of sample; in the rolling test they lower the AUC for logistic regression, the forest and boosting. In the fixed split only the decision tree (+) and boosting (-) have intervals that exclude zero, in opposite directions.
  These models describe which weeks look like large-move weeks given what diesel, soybean oil and trading did the same week; they are not a forecast.

## Spot-check of the automatic Federal Register labels (`tables/fr_label_spot_check.csv`)

A stratified sample of 47 of the 226 documents (6 per category, all 5 court notices, 6 each from admin and off-topic) was read by hand.
Of the 37 sampled documents in the seven categories used by the models: 31 correct (including 2 relabelled, below), 4 correct but procedural
(public-hearing notices, which put a "volume-rule" or "program-rule" week on the date of a hearing rather than on new information) and 2 questionable:
a Canadian petition on the aggregate compliance approach labelled "pathway", and a general "Fuels Regulatory Streamlining" rule labelled
"program rule". Questionable documents were left as labelled. The file is a manual review record: 47 documents read by hand, with the author's verdict for each.

Two decisions taken after the spot-check:
* **Court notices.** The abstracts of all 5 "litigation" notices were read. All five concern the RFS: Sinclair's challenge to the denial of small
  refinery exemption extensions (2015), the anti-backsliding study (2019), a small refinery hardship petition (2020), a quality assurance plan
  auditor (2022) and Endangered Species Act consultation for the RFS rules (2023). The label stays "litigation".
* **Compliance deadlines.** Extensions of RFS compliance and reporting deadlines change when RINs have to be retired, and the hand-dated list already
  treats the 2025 deadline extension as an event, so these documents are now a separate category, "compliance_deadline" (8 documents, taken from "admin";
  a December 2024 cellulosic waiver that also extends a deadline stays "waiver"). They enter the pooled "other regulation" flag and the
  weeks-since features. The scripts were re-run: the regression and classifier tables and figures changed in the second decimal
  (the SRE and grant-rate results did not), and no conclusion changed.

## Known limits

* Only 7 SRE decision weeks (4 with a positive grant rate). The grant-rate result can only be described; the randomisation p-value is the one to quote.
* Large-move weeks are uneven over time (none in 2016 to 2017, 2020, 2022 or 2023, and 15 in 2024), so one test period is thin; the rolling test is also reported.
* Hand-dated list: 10 events besides the 7 SRE batches, all from 2020 to 2026.
* Federal Register documents are dated by publication, which can follow the announcement; the week-before check shows the result does not change.
* Weekly data cannot show what happened inside a week. Soybean oil is a futures price and diesel is the New York Harbor spot price, not retail.
* Federal Register labels: see the spot-check above.

## Link to the course

The project uses the course tools for Python, pandas, matplotlib and scikit-learn: linear regression with dummy variables, logistic regression, decision trees, random forest and gradient boosting, train and test split with a chronological split and a naive baseline, standardising on the training data only, and the confusion-matrix metrics (precision, recall). Beyond the course, it adds Newey-West standard errors (statsmodels), a randomisation test for the seven decision weeks, AUC and ROC curves, and a block bootstrap for the test intervals.

## Paper source

`paper.pdf` is the report. `paper/main.tex` is its LaTeX source; it is compiled with the SIAM template (`siamart171218.cls`) in Overleaf, and the class file is not included here because SIAM's licence does not allow redistributing it alone. The figures are read from `figures/`.

## Tools

Claude (Anthropic) was used to draft `helpers.py`, `features.py`, `01_get_data.py`, `fetch_fr_rfs_events.py`, scripts 02, 04, 05 and 07, the Federal Register category rules, `00_proposal_conversation.ipynb`, this README and the first draft of the paper. After the teaching assistant's feedback it also helped to write the week-before check and to remove the stock study from the code, README and paper; I reviewed and adapted all of it and ran the scripts.

Claude (Anthropic) also drafted the slides and speaker notes for the video recording; I reviewed and adapted them.

## Author

Zildete Landim Crausaz, MSc in Finance, HEC Lausanne, Fall 2026. [LinkedIn](https://www.linkedin.com/in/zildete-landim-crausaz)