# Data sources

Every file in `data/raw/`, where it comes from, how it was obtained and when. The data-sources table in the paper lists the same sources.

| file | source | how obtained | date |
|---|---|---|---|
| `epa_rin_prices.csv` | EPA, RIN Trades and Price Information, "RIN Price Table" | Export Table, no filters; Excel file converted to CSV | 21 Oct 2026 |
| `rin_volumes.csv` | same EPA dashboard, "RIN Transaction Volumes" | Export Table, no filters; converted to CSV | 21 Oct 2026 |
| `diesel.xls` | EIA, weekly New York Harbor ultra-low-sulfur diesel spot price, $/gal (series EER_EPD2DXL0_PF4_Y35NY_DPG), dated by Friday | "Download Series History" | 1 Oct 2026 |
| `soy_oil_daily.csv`, `market_daily.csv`, `stocks_daily.csv` | Yahoo Finance (front-month soybean oil futures ZL=F, S&P 500, 18 refiner and biofuel stocks) | created by `01_get_data.py`; **not stored in the repository** | 22 Oct 2026 (last run) |
| `sre_decisions.csv` | EPA decision pages for each SRE batch | typed by hand, one row per batch, source link in each row | 21 Oct 2026 |
| `other_rfs_events.csv` | EPA, IRS, court opinions, law-firm and trade-press summaries | collected by hand, one source link per row | October 2026 |
| `fr_rfs_documents.csv` | Federal Register API (EPA documents on the RFS, 2010 to today) | `fetch_fr_rfs_events.py` | 25 Oct 2026 |

Terms: EPA, EIA, Federal Register, IRS and court documents are US government publications and can be redistributed. The Yahoo Finance data
come from the `yfinance` package, an open-source tool under the Apache-2.0 licence; the tool's own documentation says it uses Yahoo's public
APIs for research and educational purposes, that the Yahoo API is intended for personal use only, and that rights to the downloaded data are set
by Yahoo's terms of use. Those terms do not give the right to redistribute the data, so the three Yahoo files (`stocks_daily.csv`,
`market_daily.csv`, `soy_oil_daily.csv`) are listed in `.gitignore` and are not part of the public repository. Run `code/01_get_data.py` to
create them; steps 2 to 7 depend on them.
