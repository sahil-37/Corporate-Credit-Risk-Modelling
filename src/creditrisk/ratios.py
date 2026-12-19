"""Credit ratios, the Altman Z''-score, and their edge cases.

Each ratio is defined so that zero or negative denominators produce a value
with the right credit meaning (or NaN), instead of a division error or a
misleading number. Caps keep a few extreme companies from dominating.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# ratio -> (pillar, higher_is_better, plain-English definition)
RATIOS: dict[str, tuple[str, bool, str]] = {
    "current_ratio": ("Liquidity", True, "Current assets / current liabilities"),
    "cash_to_current_liabilities": ("Liquidity", True, "Cash / current liabilities"),
    "liabilities_to_assets": ("Leverage", False, "Total liabilities / total assets"),
    "debt_to_ebitda": ("Leverage", False, "Total debt / EBITDA (EBIT + D&A)"),
    "interest_coverage": ("Coverage", True, "EBIT / interest expense"),
    "fcf_to_debt": ("Coverage", True, "Free cash flow (CFO - capex) / total debt"),
    "operating_margin": ("Profitability", True, "EBIT / revenue"),
    "return_on_assets": ("Profitability", True, "Net income / total assets"),
    "cfo_to_liabilities": ("Cash flow", True, "Operating cash flow / total liabilities"),
}

DEBT_TO_EBITDA_CAP = 10.0     # debt with zero or negative EBITDA is treated as 10x
COVERAGE_CAP = (-10.0, 50.0)  # no interest expense counts as 50x
FCF_TO_DEBT_CAP = (-1.0, 2.0) # no debt counts as 200%


def _div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = a / b
    out[~np.isfinite(out)] = np.nan
    return out


def compute_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Add the nine credit ratios to a frame of standardised financials."""
    out = df.copy()
    debt = out["total_debt"]
    ebitda = out["ebit"] + out["d_and_a"].fillna(0)
    fcf = out["cfo"] - out["capex"].fillna(0)  # missing capex = asset-light, treated as 0

    out["current_ratio"] = _div(out["current_assets"], out["current_liabilities"])
    out["cash_to_current_liabilities"] = _div(out["cash"], out["current_liabilities"])
    out["liabilities_to_assets"] = _div(out["total_liabilities"], out["total_assets"])

    d2e = _div(debt, ebitda)
    d2e = np.where((debt > 0) & (ebitda <= 0), DEBT_TO_EBITDA_CAP, d2e)
    d2e = np.where(debt == 0, 0.0, d2e)
    out["debt_to_ebitda"] = np.clip(d2e, 0, DEBT_TO_EBITDA_CAP)

    cov = _div(out["ebit"], out["interest_expense"])
    no_interest = out["interest_expense"].fillna(0).le(0) & debt.eq(0)
    cov = np.where(no_interest, COVERAGE_CAP[1], cov)
    out["interest_coverage"] = np.clip(cov, *COVERAGE_CAP)

    f2d = np.where(debt == 0, FCF_TO_DEBT_CAP[1], _div(fcf, debt))
    out["fcf_to_debt"] = np.clip(f2d, *FCF_TO_DEBT_CAP)

    out["operating_margin"] = _div(out["ebit"], out["revenue"])
    out["return_on_assets"] = _div(out["net_income"], out["total_assets"])
    out["cfo_to_liabilities"] = _div(out["cfo"], out["total_liabilities"])
    out["altman_z2"] = altman_z2(out)
    return out


def altman_z2(df: pd.DataFrame) -> pd.Series:
    """Altman Z''-score (1995 version for non-manufacturing firms).

    Z'' = 6.56 X1 + 3.26 X2 + 6.72 X3 + 1.05 X4, where
    X1 = working capital / total assets, X2 = retained earnings / total assets,
    X3 = EBIT / total assets, X4 = book equity / total liabilities.
    Zones: above 2.60 safe, 1.10-2.60 grey, below 1.10 distress.
    """
    ta = df["total_assets"]
    x1 = _div(df["current_assets"] - df["current_liabilities"], ta)
    x2 = _div(df["retained_earnings"], ta)
    x3 = _div(df["ebit"], ta)
    x4 = _div(df["equity_incl_nci"], df["total_liabilities"])
    return pd.Series(6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4, index=df.index)


def z2_zone(z: pd.Series) -> pd.Series:
    return pd.cut(z, [-np.inf, 1.10, 2.60, np.inf], labels=["Distress", "Grey", "Safe"])
