# Corporate credit risk: a NASDAQ-100 credit screen from SEC filings

**Which large companies have the strongest and weakest balance sheets, and why?** I scored 90 NASDAQ-100 companies on nine standard credit ratios taken straight from their latest 10-K filings, grouped them into four credit profiles with K-means, and checked the results against the Altman Z″-score.

📄 **[Full report (PDF, 10 pages)](docs/REPORT.pdf)** · 📝 **[Report on GitHub](docs/REPORT.md)** · 📊 **[Scores for all 90 companies](results/scorecard_latest.csv)**

![Weakest and strongest 15](figures/score_ranking.png)

---

## In 30 seconds

| Finding | Evidence |
|---|---|
| **Credit strength clusters in net-cash tech** | 11 "net-cash compounders" (Copart, Micron, Palantir, NVIDIA, Intuitive Surgical…) carry almost no debt and score a median **88/100** |
| **Weak scores come from two very different places** | *Leveraged but cash-generating* firms (utilities, staples, telecoms: debt 2.5× EBITDA, interest covered 6.3×) and *loss-making* firms (Intel, Moderna, Rocket Lab: interest not covered by earnings) |
| **CoreWeave is the weakest credit in the index** | Score 8: current ratio 0.46, liabilities 93% of assets, debt 8.9× EBITDA |
| **The scorecard agrees with an independent distress model** | Rank correlation **0.81** with Altman Z″; same broad verdict for **79%** of companies; every "Strong" company is in Z″'s safe zone |
| **Disagreements are explainable** | Z″ flags Amgen, O'Reilly and Starbucks as distressed because buybacks pushed retained earnings below zero, not because their operations are weak |
| **Scores are stable** | **0.86** rank correlation with the prior fiscal year |

---

## How it works

| Step | What happens | Where |
|---|---|---|
| **Data** | Pull every company's tagged financials from the SEC's free XBRL API; standardise 23 line items using ordered tag fallbacks; keep only annual 10-K values, latest restatement wins | [`edgar.py`](src/creditrisk/edgar.py) |
| **Ratios** | Nine ratios across liquidity, leverage, coverage, profitability and cash flow, with explicit rules for zero or negative denominators | [`ratios.py`](src/creditrisk/ratios.py) |
| **Scorecard** | Each ratio → percentile (direction-aware) → five pillar scores → 0–100 composite → tier | [`scoring.py`](src/creditrisk/scoring.py) |
| **Segments** | K-means on winsorised, standardised ratios; *k* = 4 chosen on silhouette **and** bootstrap stability (ARI 0.86) | [`scoring.py`](src/creditrisk/scoring.py) |
| **Validation** | Altman Z″ (1995, non-manufacturers), year-over-year rank stability, 12 unit and data tests | [`tests/`](tests/) |

![Segment profiles](figures/segment_profiles.png)

| Segment | Companies | Profile | Examples |
|---|---|---|---|
| 1. Net-cash compounders | 11 | No debt, current ratio ~4.9 | CPRT, MU, NVDA, ISRG, PLTR |
| 2. Profitable, low leverage | 30 | 32% operating margin, 0.6× debt/EBITDA | MSFT, AAPL, GOOGL, META, AVGO |
| 3. Leveraged, cash-generative | 41 | 2.5× debt/EBITDA, interest covered 6.3× | AMZN, WMT, PEP, TMUS, XEL |
| 4. Loss-making | 8 | Liquid, but negative operating income | INTC, MRNA, CRWD, DDOG, TTWO |

---

## What changed from the 2024 version

The [original notebook](original/Credit_Risk_Modelling.ipynb) had the right idea (ratios → K-means → ranked clusters) but couldn't be rerun or trusted. The rebuild fixes:

- **An exposed API key.** It was hard-coded in the public notebook and is now removed. Data now comes from the SEC, which needs no key.
- **A notebook that didn't run.** Two variables were never defined and the clustering cells had no output. It is now a script pipeline with a committed, dated data snapshot and CI.
- **A mislabelled ratio.** "Operating cash flow to sales" actually used *financing* cash flow.
- **A `+1` added to every number** before computing ratios. This distorted FMP's precomputed ratios and turned zero debt into $1, so FCF/debt reached the billions.
- **Debt/equity as the leverage measure,** which turns negative (reads as "safest") for companies with negative equity, like Starbucks and O'Reilly.
- **Rankings attached to the wrong table** in the final step.
- **No validation and *k* chosen by elbow alone.** The original's *k* = 5 is less stable (ARI 0.77) than *k* = 4.

Details are in [section 7 of the report](docs/REPORT.md#7-changes-from-the-2024-notebook).

---

## Limitations

Scores are **relative to the NASDAQ-100** (large, mostly investment-grade, tech-heavy) and are not default probabilities. There is no free ratings or default data to validate against, so validation relies on Altman Z″ and on stability over time. Sector norms, such as utilities' structurally high leverage, are not adjusted for. Section 6 of the report has the full list.

---

## Run it

```bash
pip install -r requirements.txt
python run_all.py          # scores, segments, validation, figures, from the committed snapshot (offline)
pytest -q                  # 12 tests: ratio edge cases, tag selection, snapshot integrity

# optional: refresh data from SEC EDGAR (~300 MB download, cached in data/raw/)
SEC_USER_AGENT="Your Name you@example.com" python scripts/fetch_data.py
```

```
src/creditrisk/
  edgar.py        SEC companyfacts download + line-item standardisation
  ratios.py       nine credit ratios, edge-case rules, Altman Z″
  scoring.py      percentile scorecard, K-means segmentation, stability
  figures.py      report charts
scripts/
  fetch_data.py   builds data/financials.csv from EDGAR
  build_report.py renders docs/REPORT.md to PDF
run_all.py        end-to-end analysis
data/             financials.csv snapshot (1,263 company-years) + index constituents
results/          scorecard, segment profiles, validation tables
docs/             REPORT.md / REPORT.pdf
original/         2024 notebook (API key removed)
```

**Data:** SEC EDGAR XBRL companyfacts, snapshot 19 Dec 2026; fiscal years ending Nov 2025 to Nov 2026. Index membership from Wikipedia's NASDAQ-100 list on the same date.
