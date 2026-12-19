"""Build data/financials.csv from SEC EDGAR for the NASDAQ-100.

    python scripts/fetch_data.py

Raw companyfacts JSON is cached in data/raw/ (git-ignored, ~300 MB). The
committed CSV is the dated snapshot every other step reads, so the analysis
reruns without network access.

Set SEC_USER_AGENT to "<your name or org> <contact email>" before running; the
SEC asks automated clients to identify themselves.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from creditrisk import edgar  # noqa: E402

DATA = ROOT / "data"
RAW = DATA / "raw"


def load_universe() -> pd.DataFrame:
    ndx = pd.read_csv(DATA / "nasdaq100_constituents_wikipedia.csv")
    ndx = ndx.rename(columns={"Ticker": "ticker", "Company": "company"})
    ndx["sector"] = ndx.filter(like="ICB Industry").iloc[:, 0]
    sec = edgar.ticker_to_cik(RAW).rename(columns={"ticker": "sec_ticker"})
    sec["key"] = sec["sec_ticker"].str.upper().str.replace("-", ".", regex=False)
    ndx["key"] = ndx["ticker"].str.upper().str.replace("-", ".", regex=False)
    merged = ndx.merge(sec[["key", "cik"]], on="key", how="left")
    missing = merged[merged["cik"].isna()]
    if len(missing):
        print("No SEC CIK for:", ", ".join(missing["ticker"]))
    merged = merged.dropna(subset=["cik"]).astype({"cik": int})
    # Dual share classes (e.g. GOOGL/GOOG) share one CIK: keep the first listed.
    dupes = merged[merged.duplicated("cik", keep="first")]
    if len(dupes):
        print("Dropped duplicate share classes:", ", ".join(dupes["ticker"]))
    return merged.drop_duplicates("cik", keep="first")[["ticker", "company", "cik", "sector"]]


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    universe = load_universe()
    print(f"Universe: {len(universe)} companies")
    edgar.download_facts(universe["cik"].tolist(), RAW)
    panel = edgar.build_panel(universe, RAW)
    no_10k = sorted(set(universe["ticker"]) - set(panel["ticker"]))
    if no_10k:
        print("No US-GAAP 10-K data (foreign filers, 20-F/40-F):", ", ".join(no_10k))
    panel.to_csv(DATA / "financials.csv", index=False)
    print(f"Wrote {len(panel)} company-years for {panel['ticker'].nunique()} companies")


if __name__ == "__main__":
    main()
