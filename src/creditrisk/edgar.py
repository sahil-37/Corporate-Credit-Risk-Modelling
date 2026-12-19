"""Download and standardise annual financial statements from SEC EDGAR.

Source: the SEC's XBRL "companyfacts" API (https://data.sec.gov), which holds
every value a company has tagged in its filings. It is free and needs no key,
but the SEC asks automated clients to send a descriptive User-Agent and stay
under 10 requests a second.

Companies tag the same line item in different ways, so each field below lists
US-GAAP tags in order of preference and takes the first one reported for a
given fiscal year. Values come only from annual reports (10-K, 10-K/A); when a
year was restated, the most recently filed value wins.
"""

from __future__ import annotations

import json
import os
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

USER_AGENT = os.environ.get("SEC_USER_AGENT", "creditrisk-research-project research@example.com")
TICKERS_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"

# field -> (kind, [US-GAAP tags in order of preference])
# kind: "flow" = amount over the fiscal year; "instant" = balance at year end.
FIELDS: dict[str, tuple[str, list[str]]] = {
    "revenue": ("flow", [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueNet",
        "RegulatedAndUnregulatedOperatingRevenue",  # utilities
    ]),
    "cost_of_revenue": ("flow", [
        "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices",
    ]),
    "gross_profit": ("flow", ["GrossProfit"]),
    "operating_income": ("flow", ["OperatingIncomeLoss"]),
    "net_income": ("flow", [
        "NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic",
    ]),
    "pretax_income": ("flow", [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ]),
    "interest_expense": ("flow", [
        "InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt",
        "InterestAndDebtExpense", "InterestExpenseLongTermDebt", "InterestExpenseBorrowings",
        "InterestPaidNet",  # last resort: cash interest paid, close to expense for most issuers
    ]),
    "d_and_a": ("flow", [
        "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
        "DepreciationAmortizationAndAccretionNet", "Depreciation",
    ]),
    "cfo": ("flow", [
        "NetCashProvidedByUsedInOperatingActivities",
        "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    ]),
    "capex": ("flow", [
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
        "PaymentsToExploreAndDevelopOilAndGasProperties", "PaymentsToAcquireOtherProductiveAssets",
    ]),
    "total_assets": ("instant", ["Assets"]),
    "current_assets": ("instant", ["AssetsCurrent"]),
    "current_liabilities": ("instant", ["LiabilitiesCurrent"]),
    "total_liabilities": ("instant", ["Liabilities"]),
    "equity": ("instant", [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ]),
    "equity_incl_nci": ("instant", [
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        "StockholdersEquity",
    ]),
    "retained_earnings": ("instant", ["RetainedEarningsAccumulatedDeficit"]),
    "cash": ("instant", [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    ]),
    # Debt pieces, combined in build_debt(). Leases are excluded throughout.
    "debt_total_incl_current": ("instant", [
        "LongTermDebt", "DebtLongtermAndShorttermCombinedAmount", "DebtInstrumentCarryingAmount",
        "DebtAndCapitalLeaseObligations",  # includes finance leases (e.g. CSX)
    ]),
    "debt_noncurrent": ("instant", [
        "LongTermDebtNoncurrent", "UnsecuredLongTermDebt", "LongTermNotesPayable",
        "ConvertibleLongTermNotesPayable", "ConvertibleDebtNoncurrent", "SeniorNotes",
        "LongTermDebtAndCapitalLeaseObligations",
    ]),
    "debt_current": ("instant", [
        "LongTermDebtCurrent", "DebtCurrent", "ConvertibleNotesPayableCurrent",
        "ConvertibleDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent",
    ]),
    "short_term_borrowings": ("instant", ["ShortTermBorrowings"]),
    "commercial_paper": ("instant", ["CommercialPaper"]),
}

ANNUAL_FORMS = {"10-K", "10-K/A"}

# Companies known to carry debt that is only reported under company-specific
# (non-US-GAAP) tags, so "no debt tag" must not be read as "no debt".
UNTAGGED_DEBT = {"PCAR"}  # PACCAR Financial Services borrowings


def _get(url: str, session: requests.Session) -> requests.Response:
    for attempt in range(4):
        r = session.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
        if r.status_code == 200:
            return r
        if r.status_code in (429, 503):
            time.sleep(2 ** attempt)
            continue
        r.raise_for_status()
    r.raise_for_status()
    return r


def ticker_to_cik(cache: Path) -> pd.DataFrame:
    path = cache / "company_tickers_exchange.json"
    if not path.exists():
        path.write_bytes(_get(TICKERS_URL, requests.Session()).content)
    raw = json.loads(path.read_text())
    return pd.DataFrame(raw["data"], columns=raw["fields"])


def download_facts(ciks: list[int], cache: Path) -> None:
    """Cache companyfacts JSON for each CIK (skips files already downloaded)."""
    session = requests.Session()
    for cik in ciks:
        path = cache / f"CIK{cik:010d}.json"
        if path.exists():
            continue
        r = _get(FACTS_URL.format(cik=cik), session)
        path.write_bytes(r.content)
        time.sleep(0.15)  # stay well under the SEC's 10 requests/second


def _annual_series(facts: dict, tag: str, kind: str) -> pd.Series:
    """Values of one tag from annual reports, indexed by period end date."""
    node = facts.get("facts", {}).get("us-gaap", {}).get(tag)
    if not node or "USD" not in node.get("units", {}):
        return pd.Series(dtype=float)
    df = pd.DataFrame(node["units"]["USD"])
    df = df[df["form"].isin(ANNUAL_FORMS)]
    if df.empty:
        return pd.Series(dtype=float)
    df["end"] = pd.to_datetime(df["end"])
    if kind == "flow":
        if "start" not in df:
            return pd.Series(dtype=float)
        days = (df["end"] - pd.to_datetime(df["start"])).dt.days
        df = df[(days >= 340) & (days <= 380)]
    df = df.sort_values("filed").drop_duplicates("end", keep="last")
    return df.set_index("end")["val"].astype(float).sort_index()


def fiscal_year_ends(facts: dict) -> list[pd.Timestamp]:
    """Fiscal year-end dates: period ends of the 10-K filings themselves."""
    node = facts.get("facts", {}).get("us-gaap", {}).get("Assets")
    if not node or "USD" not in node.get("units", {}):
        return []  # no US-GAAP filings in US dollars
    df = pd.DataFrame(node["units"]["USD"])
    df = df[df["form"].isin(ANNUAL_FORMS) & (df["fp"] == "FY")]
    # Each 10-K reports two balance sheets; the filing's own period is the later one.
    ends = pd.to_datetime(df.groupby("accn")["end"].max())
    return sorted(set(ends))


def extract_company(facts: dict) -> pd.DataFrame:
    """One row per fiscal year, one column per field (NaN where not reported)."""
    ends = fiscal_year_ends(facts)
    if not ends:
        return pd.DataFrame()
    out = pd.DataFrame(index=pd.DatetimeIndex(ends, name="period_end"))
    for field, (kind, tags) in FIELDS.items():
        col = pd.Series(index=out.index, dtype=float)
        source = pd.Series(index=out.index, dtype=object)
        for tag in tags:
            s = _annual_series(facts, tag, kind)
            if s.empty:
                continue
            # tolerate a few days' mismatch between tag period ends and the FY end
            s = s.reindex(out.index, method="nearest", tolerance=pd.Timedelta(days=7))
            fill = col.isna() & s.notna()
            col[fill] = s[fill]
            source[fill] = tag
        out[field] = col
        if field in ("revenue", "interest_expense", "capex", "debt_total_incl_current", "debt_noncurrent"):
            out[f"{field}_tag"] = source
    return out


def build_debt(df: pd.DataFrame) -> pd.DataFrame:
    """Total financial debt (excluding leases) from whichever pieces are tagged."""
    long_term = df["debt_total_incl_current"].where(
        df["debt_total_incl_current"].notna(),
        df[["debt_noncurrent", "debt_current"]].sum(axis=1, min_count=1),
    )
    short = df[["short_term_borrowings", "commercial_paper"]].sum(axis=1, min_count=1)
    total = pd.concat([long_term, short], axis=1).sum(axis=1, min_count=1)
    df["debt_reported"] = total.notna()
    df["total_debt"] = total.fillna(0.0)  # no debt tag at all is treated as no debt (flagged)
    return df


def fill_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Fill fields that can be derived from others when not tagged directly."""
    gp = df["revenue"] - df["cost_of_revenue"]
    df["gross_profit"] = df["gross_profit"].fillna(gp)
    tl = df["total_assets"] - df["equity_incl_nci"]
    df["total_liabilities_derived"] = df["total_liabilities"].isna() & tl.notna()
    df["total_liabilities"] = df["total_liabilities"].fillna(tl)
    # EBIT: operating income where tagged, else pre-tax income plus interest expense
    ebit_proxy = df["pretax_income"] + df["interest_expense"].fillna(0)
    df["ebit_is_proxy"] = df["operating_income"].isna() & ebit_proxy.notna()
    df["ebit"] = df["operating_income"].fillna(ebit_proxy)
    return build_debt(df)


def build_panel(universe: pd.DataFrame, cache: Path) -> pd.DataFrame:
    """Standardised panel for every company in ``universe`` (columns: ticker, cik, ...)."""
    frames = []
    for row in universe.itertuples():
        path = cache / f"CIK{row.cik:010d}.json"
        if not path.exists():
            continue
        facts = json.loads(path.read_text())
        df = extract_company(facts)
        if df.empty:
            continue
        df = fill_derived(df).reset_index()
        if row.ticker in UNTAGGED_DEBT:
            df.loc[~df["debt_reported"], "total_debt"] = float("nan")
        df.insert(0, "ticker", row.ticker)
        df.insert(1, "company", row.company)
        df.insert(2, "cik", row.cik)
        df.insert(3, "sector", row.sector)
        frames.append(df)
    panel = pd.concat(frames, ignore_index=True)
    panel["snapshot_date"] = date.today().isoformat()
    return panel
