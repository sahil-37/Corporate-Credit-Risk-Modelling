---
title: "NASDAQ-100 Corporate Credit Screen"
subtitle: "A transparent scorecard and segmentation built from SEC filings"
author: "Sahil Sood"
date: "December 2026 · data snapshot 19 Dec 2026 · fiscal years ending Nov 2025 to Nov 2026"
---

## 1. Summary

This report ranks 90 NASDAQ-100 companies by balance-sheet and cash-flow strength, using only numbers from their latest annual reports (10-K) filed with the SEC. Each company gets a 0–100 credit-strength score built from nine standard credit ratios, a tier, and one of four segments found by clustering.

**Main findings**

- **Credit strength is concentrated in large technology firms with net cash.** The 11 "net-cash compounders" (e.g. Copart, Micron, Palantir, NVIDIA, Intuitive Surgical) carry almost no debt and score a median 88. Technology is the strongest sector (median score 62 across 42 companies).
- **The weakest scores belong to two very different groups.**
  - *Leveraged but cash-generating firms* (41 companies): utilities, consumer staples, telecoms and buyback-heavy consumer names. Debt is meaningful (median 2.5× EBITDA) but is serviced from steady cash flow (interest covered 6.3×).
  - *Loss-making firms* (8 companies), including Intel, Moderna, Rocket Lab and Take-Two. Liquidity is fine, but negative operating income means interest isn't covered from earnings.
- **CoreWeave is the weakest credit in the index** (score 8): current ratio 0.46, liabilities 93% of assets, debt 8.9× EBITDA, and slightly negative operating income.
- **The scorecard agrees with the Altman Z″-score**, an independent and widely used distress model: rank correlation 0.81, and the same broad verdict for 79% of companies. Where the two disagree, the disagreement is explainable and covered in Section 5.
- **The scores are stable:** they correlate 0.86 with the same calculation one fiscal year earlier.

## 2. Data

| | |
|---|---|
| Source | SEC EDGAR XBRL "companyfacts" API (official, free, no key) |
| Universe | NASDAQ-100 constituents as listed on Wikipedia, 19 Dec 2026 (101 tickers) |
| Companies with usable data | 91; 90 scored (see below) |
| Periods | Latest fiscal year per company (ends Nov 2025 to Nov 2026); full history back to 2009 kept for checks |
| Snapshot | `data/financials.csv`, 1,263 company-years, committed so the analysis reruns offline |

**Excluded:**

- GOOG: second share class of Alphabet, same filer as GOOGL.
- Nine companies with no US-GAAP 10-K data, either foreign filers using 20-F/40-F or listings too recent to have filed one: ARM, ASML, CCEP, FER, HONA, NBIS, PDD, SPCX, TRI.
- PACCAR (PCAR) is not scored. Its finance arm's balance sheet is unclassified, with no current assets or liabilities, and its debt sits in company-specific tags, which leaves only 4 of the 9 ratios.

**Standardising line items.** Companies tag the same item differently, e.g. revenue as `Revenues` or `RevenueFromContractWithCustomerExcludingAssessedTax`. Each field takes the first available tag from an ordered list (Appendix B). Only annual 10-K values are used, and where a year was restated, the most recent filing wins. A handful of gaps are filled by documented rules:

| Gap | Rule | Companies affected (latest year) |
|---|---|---|
| Total liabilities not tagged | Total assets − total equity | 24 |
| Operating income not tagged | EBIT = pre-tax income + interest expense | 4 (BKR, PCAR, KLAC, ADP) |
| Interest expense not tagged | Cash interest paid used instead | 10 |
| No debt tag at all | Debt = 0, flagged | 7 debt-free firms (e.g. ISRG, MNST, CPRT, PLTR) |
| Capex not tagged | Capex = 0 (asset-light) | 3 (ABNB, APP, ADP) |
| Interest still unknown | Coverage left blank, scored on the other 8 ratios | AAPL, DASH, PANW |

Debt excludes operating leases throughout. CSX is the one company whose only debt tag includes finance leases.

## 3. Method

### 3.1 Ratios

Nine ratios across five pillars. Each is defined so that zero or negative denominators keep their credit meaning:

| Pillar | Ratio | Definition | Better | Edge cases |
|---|---|---|---|---|
| Liquidity | Current ratio | Current assets / current liabilities | Higher | |
| | Cash / current liabilities | Cash / current liabilities | Higher | |
| Leverage | Liabilities / assets | Total liabilities / total assets | Lower | Works with negative equity, unlike debt/equity |
| | Debt / EBITDA | Total debt / (EBIT + D&A) | Lower | No debt = 0×; debt with EBITDA ≤ 0 = 10× (cap) |
| Coverage | Interest coverage | EBIT / interest expense | Higher | No debt and no interest = 50× (cap); capped at −10× |
| | FCF / debt | (Operating cash flow − capex) / debt | Higher | No debt = 200% (cap); capped at −100% |
| Profitability | Operating margin | EBIT / revenue | Higher | |
| | Return on assets | Net income / total assets | Higher | |
| Cash flow | CFO / liabilities | Operating cash flow / total liabilities | Higher | |

### 3.2 Scorecard

1. Convert each ratio to a percentile rank within the 90 companies, flipped where lower is better, so 100 always means strongest.
2. Average the ratio percentiles within each pillar, then average the five pillars equally to get a 0–100 score. Missing ratios are skipped, not imputed.
3. Map scores to tiers: **Strong** ≥ 70, **Adequate** 50–70, **Weaker** 30–50, **Weakest** < 30.

Scores are **relative**: a score of 30 means weak compared with other NASDAQ-100 companies, not likely to default. The universe is large-cap and mostly investment-grade.

### 3.3 Segmentation

K-means clustering on the nine ratios. Each ratio is winsorised at the 5th and 95th percentiles, missing values are filled with the median, and everything is standardised. Two diagnostics guided the number of segments (*k*):

![Choosing the number of segments](../figures/k_selection.png)

Two segments separate best but say little: roughly "strong" versus "the rest". **Four segments are the most stable choice.** Re-clustering 100 bootstrap resamples reproduces the same groups with a median adjusted Rand index of 0.86, against 0.77 for the original notebook's five. Segments are numbered from strongest to weakest mean score.

### 3.4 Validation

There is no free source of credit ratings or default outcomes for these companies, so the score can't be checked against ground truth. Instead it is checked three ways:

1. **Against the Altman Z″-score** (Altman, 1995 version for non-manufacturers), computed from the same filings: Z″ = 6.56·(working capital/assets) + 3.26·(retained earnings/assets) + 6.72·(EBIT/assets) + 1.05·(book equity/liabilities). Above 2.60 is the "safe" zone, 1.10–2.60 "grey", and below 1.10 "distress".
2. **Over time:** recompute the score on each company's previous fiscal year and compare ranks.
3. **Unit tests** on every ratio's edge cases, on the tag-selection logic, and on the snapshot itself (coverage, balance-sheet identity).

## 4. Results

### 4.1 Scores

![Weakest and strongest 15](../figures/score_ranking.png)

| Tier | Companies |
|---|---|
| Strong (≥ 70) | 20 |
| Adequate (50–70) | 22 |
| Weaker (30–50) | 29 |
| Weakest (< 30) | 19 |

By sector, utilities score lowest (median 16, 4 companies), then consumer staples (25) and telecoms (31). Technology (62) and health care (54) score highest. The full table is in [`results/scorecard_latest.csv`](../results/scorecard_latest.csv).

### 4.2 Segments

![Segment profiles](../figures/segment_profiles.png)

Median raw values by segment:

| | 1. Net-cash compounders | 2. Profitable, low leverage | 3. Leveraged, cash-generative | 4. Loss-making |
|---|---|---|---|---|
| Companies | 11 | 30 | 41 | 8 |
| Current ratio | 4.9 | 1.8 | 1.1 | 2.9 |
| Liabilities / assets | 16% | 49% | 70% | 42% |
| Debt / EBITDA | 0.0× | 0.6× | 2.5× | 10× (cap) |
| Interest coverage | no interest | 35× | 6.3× | −6.3× |
| Operating margin | 29% | 32% | 17% | −5% |
| Median score | 88 | 63 | 33 | 28 |
| Examples | CPRT, MU, NVDA, ISRG, PLTR | MSFT, AAPL, GOOGL, META, AVGO | AMZN, WMT, PEP, TMUS, XEL | INTC, MRNA, CRWD, DDOG, TTWO |

- **Segment 1** firms could repay all their debt many times over from cash. Their liquidity is extreme: a median current ratio of 4.9.
- **Segment 2** holds most mega-cap technology. They are very profitable and carry modest debt, but their liquidity ratios are ordinary because they return cash to shareholders.
- **Segment 3** is the largest and most varied group. Its common thread is real leverage serviced by steady cash flow: utilities, staples, telecoms, retailers, and firms that have borrowed to fund buybacks.
- **Segment 4** looks liquid but has no operating earnings. Its risk is cash burn, not leverage.

## 5. Where the scorecard and Altman Z″ disagree

![Score vs Altman Z″](../figures/score_vs_altman.png)

| | Z″ safe | Z″ grey | Z″ distress |
|---|---|---|---|
| Strong | 20 | 0 | 0 |
| Adequate | 19 | 3 | 0 |
| Weaker | 10 | 15 | 4 |
| Weakest | 6 | 6 | 7 |

Every company the scorecard calls Strong is in the Z″ safe zone, and none it calls Strong or Adequate is in distress. The disagreements fall into two explainable groups.

**Z″ "distress", but the business is sound: buybacks, not losses.** Amgen (Z″ 0.14), O'Reilly (0.09), Starbucks (−0.90) and Take-Two (−1.58) all sit in the distress zone. For Amgen, O'Reilly and Starbucks, the cause is retained earnings driven below zero by years of share buybacks, which Z″ reads as accumulated losses. Starbucks and O'Reilly have negative book equity for the same reason. Their operations are healthy: interest coverage of 3.3×, 14.7× and 7.0×, and operating margins of 10–25%. The scorecard still places them low, because they are genuinely leveraged, but it doesn't treat them as distressed. Take-Two is different: its retained earnings are negative *and* it is currently loss-making, so both measures agree it is weak.

**Z″ "safe", but the company is losing money.** Intel (Z″ 3.24), Moderna (5.12), Rocket Lab (3.83) and Axon (3.38) get safe-zone Z″ scores because Z″ rewards cash, working capital and past retained earnings. The scorecard places them in the Weakest tier because current operating income doesn't cover interest. Moderna's operating margin is −158%, and Intel's interest coverage is −2.0×. Z″ looks backward at the balance sheet; the scorecard gives equal weight to current earnings and cash flow.

**Utilities** (Xcel, Exelon, AEP) are weak on both measures: liabilities about 72% of assets, debt about 6× EBITDA, interest covered only 1.8–2.6×. That is normal for regulated utilities, whose regulated returns support more leverage. Scoring each company against its own sector would place them higher (see Limitations).

## 6. Limitations

- **No ground truth.** Without ratings or default data, the score is validated only against another model and against itself over time. A natural next step is to map tiers to agency ratings where they are available.
- **Relative, single-universe scoring.** Percentiles are computed within the NASDAQ-100, which is mostly large, investment-grade and technology-heavy. The same company would score differently in a broader universe, and sector norms (utilities, staples) are not adjusted for.
- **One fiscal year.** Fiscal year-ends span Nov 2025 to Nov 2026, and trends aren't scored.
- **Accounting data only.** There are no market signals (equity volatility, credit spreads), and nothing beyond the balance sheet, such as debt maturities or covenants.
- **Tag coverage.** Standard XBRL tags miss some items; Appendix B lists every substitution. PACCAR is unscored, and Apple, DoorDash and Palo Alto have no interest-coverage ratio.

## 7. Changes from the 2024 notebook

The [original notebook](../original/Credit_Risk_Modelling.ipynb) used the same idea (ratios, K-means, cluster ranking). Rebuilding it fixed these problems:

| Issue in the original | Effect | Fix |
|---|---|---|
| API key hard-coded in a public notebook | Credential exposed | Key removed; data now from the SEC, which needs no key |
| `X_2022` and `ratio_rank_cols` never defined; clustering cells have no saved output | Notebook doesn't run end to end; results can't be reproduced | Script pipeline, committed data snapshot, CI |
| "Operating cash flow to sales" used financing cash flow | Firms paying down debt or buying back stock looked worse | Correct operating cash flow |
| Added 1 to every numeric column before computing ratios | Shifted every field, including FMP's precomputed ratios (a 0.4 gross-profit ratio became 1.4), and turned zero debt into 1 dollar, so FCF/debt reached the billions | Explicit edge-case rules and caps (Section 3.1) |
| Debt / equity as the leverage measure | Negative equity (SBUX, ORLY) makes debt/equity negative, which reads as safest | Liabilities / assets and debt / EBITDA |
| Final ranking used the wrong table (2023 cluster means for the all-years clusters) | Rankings attached to the wrong segments | Segments ranked by their own mean score |
| *k* = 5 from the elbow plot alone | Less stable segments (bootstrap ARI 0.77) | *k* chosen on silhouette plus stability (*k* = 4, ARI 0.86) |
| No validation | Unknown whether "risk" ordering meant anything | Altman Z″, year-over-year check, tests |
| Random 60 of 101 index members, data not saved | Not reproducible | Full index, dated snapshot |

## Appendix A: Reproducing

```bash
pip install -r requirements.txt
python run_all.py                       # scores, segments, validation, figures (offline)
pytest -q                               # unit tests and snapshot checks
SEC_USER_AGENT="Your Name you@example.com" python scripts/fetch_data.py   # refresh from EDGAR
python scripts/build_report.py          # rebuild docs/REPORT.pdf
```

## Appendix B: XBRL tags used (in order of preference)

| Field | Tags |
|---|---|
| Revenue | Revenues; RevenueFromContractWithCustomerExcludingAssessedTax; …IncludingAssessedTax; SalesRevenueNet; RegulatedAndUnregulatedOperatingRevenue |
| Operating income (EBIT) | OperatingIncomeLoss; else pre-tax income + interest expense |
| Net income | NetIncomeLoss; ProfitLoss; NetIncomeLossAvailableToCommonStockholdersBasic |
| Interest expense | InterestExpense; InterestExpenseNonoperating; InterestExpenseDebt; InterestAndDebtExpense; InterestExpenseLongTermDebt; InterestExpenseBorrowings; InterestPaidNet |
| D&A | DepreciationDepletionAndAmortization; DepreciationAndAmortization; DepreciationAmortizationAndAccretionNet; Depreciation |
| Operating cash flow | NetCashProvidedByUsedInOperatingActivities (…ContinuingOperations) |
| Capex | PaymentsToAcquirePropertyPlantAndEquipment; PaymentsToAcquireProductiveAssets; PaymentsToExploreAndDevelopOilAndGasProperties; PaymentsToAcquireOtherProductiveAssets |
| Balance sheet | Assets; AssetsCurrent; LiabilitiesCurrent; Liabilities (else assets − equity); StockholdersEquity (incl. NCI); RetainedEarningsAccumulatedDeficit; CashAndCashEquivalentsAtCarryingValue |
| Debt | LongTermDebt (incl. current) or noncurrent + current pieces (incl. unsecured, convertible and senior notes), plus ShortTermBorrowings and CommercialPaper. Leases excluded except where only a combined tag exists. |
