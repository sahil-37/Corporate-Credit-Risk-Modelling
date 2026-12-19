"""Score, segment and validate the NASDAQ-100 from the committed EDGAR snapshot.

    python run_all.py

Reads data/financials.csv (see scripts/fetch_data.py) and writes results/ and figures/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from creditrisk import figures, ratios, scoring  # noqa: E402

RESULTS, FIGURES = ROOT / "results", ROOT / "figures"
K = 4
SEGMENT_NAMES = {
    1: "Net-cash compounders",
    2: "Profitable, low leverage",
    3: "Leveraged, cash-generative",
    4: "Loss-making",
}
DISCUSSED = ["CRWV", "XEL", "INTC", "MRNA", "RKLB", "AXON", "AMGN", "SBUX", "TTWO", "ORLY"]


def latest_year(panel: pd.DataFrame, offset: int = 0) -> pd.DataFrame:
    """Each company's latest fiscal year (offset=1 for the year before)."""
    g = panel.sort_values("period_end").groupby("ticker")
    return g.nth(-1 - offset).set_index("ticker")


def main():
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    panel = ratios.compute_ratios(pd.read_csv(ROOT / "data" / "financials.csv", parse_dates=["period_end"]))

    df = latest_year(panel)
    unscored = df[~scoring.eligible(df)]
    df = df[scoring.eligible(df)]
    df = df.join(scoring.scorecard(df))
    df["z2_zone"] = ratios.z2_zone(df["altman_z2"])

    # --- choose k and segment
    x = scoring.feature_matrix(df)
    ksel = scoring.choose_k(x)
    ksel["stability_ari"] = [np.median(scoring.bootstrap_stability(x, k, n_boot=100)) for k in ksel["k"]]
    df["segment"] = scoring.segment(df, K)
    df["segment_name"] = df["segment"].map(SEGMENT_NAMES)

    # --- validation
    prev = latest_year(panel, offset=1)
    prev = prev[scoring.eligible(prev)]
    prev_score = scoring.scorecard(prev)["score"].rename("score_prior_year")
    yoy = df[["score"]].join(prev_score, how="inner").dropna()
    rho_z, _ = spearmanr(df["score"], df["altman_z2"], nan_policy="omit")
    rho_yoy, _ = spearmanr(yoy["score"], yoy["score_prior_year"])
    crosstab = pd.crosstab(df["tier"], df["z2_zone"]).reindex(["Strong", "Adequate", "Weaker", "Weakest"])

    # --- outputs
    pct = scoring.percentile_scores(df)
    keep = (["company", "sector", "period_end", "score", "tier", "segment", "segment_name",
             "Liquidity", "Leverage", "Coverage", "Profitability", "Cash flow",
             "altman_z2", "z2_zone", "ratios_available"] + list(ratios.RATIOS))
    out = df.sort_values("score", ascending=False)[keep].copy()
    out["period_end"] = out["period_end"].dt.date
    out.round(4).to_csv(RESULTS / "scorecard_latest.csv")
    df.groupby("segment_name")[list(ratios.RATIOS) + ["score", "altman_z2"]].median().round(3) \
        .to_csv(RESULTS / "segment_profiles.csv")
    ksel.round(4).to_csv(RESULTS / "k_selection.csv", index=False)
    crosstab.to_csv(RESULTS / "tier_vs_altman_zone.csv")

    summary = {
        "companies_scored": int(len(df)),
        "not_scored_insufficient_data": unscored.index.tolist(),
        "fiscal_year_ends": [str(df["period_end"].min().date()), str(df["period_end"].max().date())],
        "snapshot_date": str(panel["snapshot_date"].iloc[0]),
        "tier_counts": df["tier"].value_counts().to_dict(),
        "segment_counts": {SEGMENT_NAMES[k]: int(v) for k, v in df["segment"].value_counts().sort_index().items()},
        "spearman_score_vs_altman_z2": round(float(rho_z), 3),
        "spearman_score_vs_prior_year": round(float(rho_yoy), 3),
        "companies_in_prior_year_check": int(len(yoy)),
        "chosen_k": K,
        "k_selection": ksel.round(3).to_dict("records"),
        "weakest_5": df.nsmallest(5, "score")[["company", "score"]].round(1).reset_index().to_dict("records"),
        "strongest_5": df.nlargest(5, "score")[["company", "score"]].round(1).reset_index().to_dict("records"),
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    figures.score_ranking(df, FIGURES / "score_ranking.png")
    figures.score_vs_altman(df, DISCUSSED, FIGURES / "score_vs_altman.png")
    figures.segment_heatmap(df, pct, SEGMENT_NAMES, FIGURES / "segment_profiles.png")
    figures.k_selection(ksel, K, FIGURES / "k_selection.png")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
