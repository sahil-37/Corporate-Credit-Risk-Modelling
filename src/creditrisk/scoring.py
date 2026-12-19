"""Transparent credit scorecard and K-means segmentation.

Scorecard: each ratio becomes a percentile within the universe (flipped where
lower is better), ratios are averaged within five pillars, and the pillars are
averaged into a 0-100 credit-strength score. Every number can be traced back to
a filing.

Segmentation: K-means on winsorised, standardised ratios, with k chosen by
silhouette score and checked for stability by bootstrap resampling.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from .ratios import RATIOS

TIERS = [(70, "Strong"), (50, "Adequate"), (30, "Weaker"), (0, "Weakest")]
MIN_RATIOS = 7  # companies with fewer of the nine ratios available are not scored


def eligible(df: pd.DataFrame) -> pd.Series:
    """True where enough ratios are available for a comparable score."""
    return df[list(RATIOS)].notna().sum(axis=1) >= MIN_RATIOS


def percentile_scores(df: pd.DataFrame) -> pd.DataFrame:
    """0-100 percentile per ratio, oriented so higher always means stronger credit."""
    out = pd.DataFrame(index=df.index)
    for ratio, (_, higher_better, _) in RATIOS.items():
        pct = df[ratio].rank(pct=True, method="average")
        out[ratio] = 100 * (pct if higher_better else 1 - pct + 1 / df[ratio].notna().sum())
    return out


def scorecard(df: pd.DataFrame) -> pd.DataFrame:
    """Pillar scores, composite score and tier for each row of ``df``."""
    pct = percentile_scores(df)
    pillars = sorted({p for p, _, _ in RATIOS.values()})
    out = pd.DataFrame(index=df.index)
    for pillar in pillars:
        cols = [r for r, (p, _, _) in RATIOS.items() if p == pillar]
        out[pillar] = pct[cols].mean(axis=1, skipna=True)
    out["score"] = out[pillars].mean(axis=1, skipna=True)
    out["tier"] = out["score"].apply(lambda s: next(name for cut, name in TIERS if s >= cut))
    out["ratios_available"] = df[list(RATIOS)].notna().sum(axis=1)
    return out


def feature_matrix(df: pd.DataFrame, winsor: float = 0.05) -> np.ndarray:
    """Winsorise each ratio at the given tails, fill gaps with the median, standardise."""
    x = df[list(RATIOS)].copy()
    for c in x:
        lo, hi = x[c].quantile([winsor, 1 - winsor])
        x[c] = x[c].clip(lo, hi).fillna(x[c].median())
    return StandardScaler().fit_transform(x)


def choose_k(x: np.ndarray, ks=range(2, 9), seed: int = 42) -> pd.DataFrame:
    rows = []
    for k in ks:
        km = KMeans(n_clusters=k, n_init=50, random_state=seed).fit(x)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(x, km.labels_)})
    return pd.DataFrame(rows)


def bootstrap_stability(x: np.ndarray, k: int, n_boot: int = 200, seed: int = 42) -> np.ndarray:
    """Adjusted Rand index between the full-sample clustering and clusterings of
    bootstrap resamples, compared on the companies each resample contains."""
    rng = np.random.default_rng(seed)
    base = KMeans(n_clusters=k, n_init=50, random_state=seed).fit(x)
    aris = []
    for _ in range(n_boot):
        idx = rng.choice(len(x), len(x), replace=True)
        km = KMeans(n_clusters=k, n_init=10, random_state=int(rng.integers(1e9))).fit(x[idx])
        aris.append(adjusted_rand_score(base.labels_[idx], km.predict(x[idx])))
    return np.array(aris)


def segment(df: pd.DataFrame, k: int, seed: int = 42) -> pd.Series:
    """Cluster labels, renumbered so segment 1 has the highest mean credit score."""
    x = feature_matrix(df)
    labels = KMeans(n_clusters=k, n_init=50, random_state=seed).fit_predict(x)
    s = pd.Series(labels, index=df.index)
    order = df.groupby(s)["score"].mean().sort_values(ascending=False).index
    return s.map({old: new for new, old in enumerate(order, start=1)})
