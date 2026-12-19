import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from creditrisk import edgar, ratios, scoring  # noqa: E402


def company(**overrides):
    base = dict(
        revenue=1000.0, ebit=200.0, d_and_a=50.0, net_income=150.0, interest_expense=20.0,
        cfo=250.0, capex=50.0, total_assets=2000.0, current_assets=600.0,
        current_liabilities=300.0, total_liabilities=1000.0, equity_incl_nci=1000.0,
        retained_earnings=500.0, cash=200.0, total_debt=500.0,
    )
    base.update(overrides)
    return pd.DataFrame([base])


# ------------------------------------------------------------------ ratios

def test_basic_ratios():
    r = ratios.compute_ratios(company()).iloc[0]
    assert r.current_ratio == pytest.approx(2.0)
    assert r.liabilities_to_assets == pytest.approx(0.5)
    assert r.debt_to_ebitda == pytest.approx(500 / 250)
    assert r.interest_coverage == pytest.approx(10.0)
    assert r.fcf_to_debt == pytest.approx(200 / 500)
    assert r.operating_margin == pytest.approx(0.2)


def test_no_debt_gets_best_values():
    r = ratios.compute_ratios(company(total_debt=0.0, interest_expense=np.nan)).iloc[0]
    assert r.debt_to_ebitda == 0.0
    assert r.interest_coverage == ratios.COVERAGE_CAP[1]
    assert r.fcf_to_debt == ratios.FCF_TO_DEBT_CAP[1]


def test_debt_with_negative_ebitda_is_worst_not_negative():
    r = ratios.compute_ratios(company(ebit=-300.0)).iloc[0]
    assert r.debt_to_ebitda == ratios.DEBT_TO_EBITDA_CAP
    assert r.interest_coverage < 0


def test_missing_interest_with_debt_stays_unknown():
    r = ratios.compute_ratios(company(interest_expense=np.nan)).iloc[0]
    assert np.isnan(r.interest_coverage)


def test_negative_equity_does_not_look_safe():
    # The original notebook used debt/equity, which turns negative (looks "good")
    # when equity is negative. Liabilities/assets keeps the right ordering.
    healthy = ratios.compute_ratios(company()).iloc[0]
    neg = ratios.compute_ratios(company(total_liabilities=2200.0, equity_incl_nci=-200.0)).iloc[0]
    assert neg.liabilities_to_assets > healthy.liabilities_to_assets


def test_altman_z2_formula():
    z = ratios.altman_z2(company()).iloc[0]
    expected = 6.56 * 300 / 2000 + 3.26 * 500 / 2000 + 6.72 * 200 / 2000 + 1.05 * 1000 / 1000
    assert z == pytest.approx(expected)
    assert list(ratios.z2_zone(pd.Series([0.5, 2.0, 3.0]))) == ["Distress", "Grey", "Safe"]


# ------------------------------------------------------------------ scorecard

def test_scorecard_orientation():
    df = pd.concat([
        company(),                                                       # healthy
        company(total_liabilities=1900.0, ebit=-100.0, cfo=10.0,
                net_income=-200.0, current_assets=200.0, cash=20.0),     # weak
        company(ebit=150.0),                                             # middling
    ], ignore_index=True)
    sc = scoring.scorecard(ratios.compute_ratios(df))
    assert sc.loc[0, "score"] > sc.loc[2, "score"] > sc.loc[1, "score"]
    assert sc["score"].between(0, 100).all()


# ------------------------------------------------------------------ EDGAR extraction

def _fact(val, end, start=None, form="10-K", fp="FY", accn="a1", filed="2025-02-01"):
    d = {"val": val, "end": end, "form": form, "fp": fp, "accn": accn, "filed": filed}
    if start:
        d["start"] = start
    return d


def test_extract_prefers_latest_filing_and_annual_periods():
    facts = {"facts": {"us-gaap": {
        "Assets": {"units": {"USD": [
            _fact(900, "2023-12-31", accn="a1"), _fact(1000, "2024-12-31", accn="a1"),
        ]}},
        "Revenues": {"units": {"USD": [
            _fact(500, "2024-12-31", "2024-01-01", filed="2025-02-01"),
            _fact(520, "2024-12-31", "2024-01-01", form="10-K/A", filed="2025-06-01"),  # restated
            _fact(130, "2024-12-31", "2024-10-01"),                                    # a quarter
        ]}},
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
            _fact(999, "2024-12-31", "2024-01-01"),  # lower-priority tag: ignored
        ]}},
    }}}
    out = edgar.extract_company(facts)
    assert list(out.index) == [pd.Timestamp("2024-12-31")]
    assert out.loc["2024-12-31", "revenue"] == 520
    assert out.loc["2024-12-31", "revenue_tag"] == "Revenues"
    assert out.loc["2024-12-31", "total_assets"] == 1000


def test_build_debt_combines_pieces_and_flags_absence():
    df = pd.DataFrame({
        "debt_total_incl_current": [np.nan, 100.0, np.nan],
        "debt_noncurrent": [80.0, np.nan, np.nan],
        "debt_current": [20.0, np.nan, np.nan],
        "short_term_borrowings": [5.0, np.nan, np.nan],
        "commercial_paper": [np.nan, 10.0, np.nan],
    })
    out = edgar.build_debt(df)
    assert list(out["total_debt"]) == [105.0, 110.0, 0.0]
    assert list(out["debt_reported"]) == [True, True, False]


# ------------------------------------------------------------------ committed snapshot

@pytest.fixture(scope="module")
def snapshot():
    path = ROOT / "data" / "financials.csv"
    if not path.exists():
        pytest.skip("snapshot not built")
    p = ratios.compute_ratios(pd.read_csv(path, parse_dates=["period_end"]))
    latest = p.sort_values("period_end").groupby("ticker").tail(1).set_index("ticker")
    latest = latest[scoring.eligible(latest)]
    return latest.join(scoring.scorecard(latest))


def test_snapshot_coverage(snapshot):
    assert len(snapshot) >= 85
    core = ["revenue", "ebit", "net_income", "cfo", "total_assets", "total_liabilities"]
    assert snapshot[core].notna().all().all()
    assert (snapshot["ratios_available"] >= 7).all()


def test_balance_sheet_identity_holds(snapshot):
    lhs = snapshot["total_liabilities"] + snapshot["equity_incl_nci"]
    gap = (lhs / snapshot["total_assets"] - 1).abs()
    # mezzanine items (redeemable NCI, etc.) can open a small gap
    assert (gap < 0.05).mean() > 0.95


def test_score_tracks_altman(snapshot):
    rho = snapshot["score"].corr(snapshot["altman_z2"], method="spearman")
    assert rho > 0.6
