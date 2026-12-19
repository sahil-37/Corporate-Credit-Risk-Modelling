"""Static report figures (PNG, light background)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from .ratios import RATIOS  # noqa: E402

BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT_2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
# diverging: red (weak) <- gray midpoint -> blue (strong)
DIVERGING = LinearSegmentedColormap.from_list(
    "credit", ["#c7372f", "#ec4647", "#f4a3a3", "#efefef", "#9dc8f7", "#338ced", "#1757ac"]
)

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 10.5, "text.color": TEXT, "axes.labelcolor": TEXT_2,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "xtick.major.size": 0, "ytick.major.size": 0,
    "legend.frameon": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.dpi": 200, "savefig.bbox": "tight",
})

PRETTY = {
    "current_ratio": "Current ratio", "cash_to_current_liabilities": "Cash / current liab.",
    "liabilities_to_assets": "Liabilities / assets", "debt_to_ebitda": "Debt / EBITDA",
    "interest_coverage": "Interest coverage", "fcf_to_debt": "FCF / debt",
    "operating_margin": "Operating margin", "return_on_assets": "Return on assets",
    "cfo_to_liabilities": "CFO / liabilities",
}


def score_ranking(df: pd.DataFrame, path: Path, n: int = 15):
    """Weakest and strongest n companies by composite score."""
    ranked = df.sort_values("score")
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.2), sharex=True)
    for ax, sub, title in [
        (axes[0], ranked.head(n).iloc[::-1], f"Weakest {n}"),
        (axes[1], ranked.tail(n), f"Strongest {n}"),
    ]:
        y = np.arange(len(sub))
        ax.barh(y, sub["score"], color=BLUE, height=0.62, zorder=2)
        for yi, (tk, row) in zip(y, sub.iterrows()):
            ax.text(row["score"] + 1.2, yi, f"{row['score']:.0f}", va="center", fontsize=9, color=TEXT)
        ax.set_yticks(y, [f"{tk}  {c[:24]}" for tk, c in zip(sub.index, sub["company"])], fontsize=9)
        ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
        ax.set_xlim(0, 105)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("Credit-strength score (0-100, percentile-based)")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.suptitle("NASDAQ-100 credit-strength scores, latest fiscal year", x=0.01, ha="left",
                 fontsize=13, fontweight="bold", y=0.99)
    fig.savefig(path)
    plt.close(fig)


def score_vs_altman(df: pd.DataFrame, labels: list[str], path: Path):
    """Composite score against Altman Z'', with the Z'' zone boundaries."""
    fig, ax = plt.subplots(figsize=(8.6, 5.8))
    z = df["altman_z2"].clip(-3, 16)
    flag = df.index.isin(labels)
    ax.axhspan(-3.5, 1.10, color="#fbe3e3", zorder=0, lw=0)
    ax.axhspan(1.10, 2.60, color="#f4f4f4", zorder=0, lw=0)
    for yv, txt in [(0.0, "Z'' distress zone (< 1.10)"), (1.85, "Grey zone"), (3.2, "Safe zone (> 2.60)")]:
        ax.text(1, yv, txt, fontsize=8.5, color=TEXT_2, va="center")
    ax.scatter(df.loc[~flag, "score"], z[~flag], s=40, color=BLUE, edgecolor=SURFACE, lw=1.5,
               zorder=3, label="Company")
    ax.scatter(df.loc[flag, "score"], z[flag], s=56, color=ORANGE, edgecolor=SURFACE, lw=1.5,
               zorder=4, label="Discussed in the report")
    offsets = {"INTC": (6, -9), "AXON": (-7, 3), "MRNA": (6, 2), "AMGN": (-7, -12), "SBUX": (7, 3), "TTWO": (7, -4),
               "ORLY": (6, 4), "CRWV": (6, 0), "NVDA": (7, 2), "AAPL": (6, 4), "XEL": (-7, 6),
               "RKLB": (7, 2)}
    for tk in labels:
        if tk not in df.index:
            continue
        dx, dy = offsets.get(tk, (6, 2))
        ax.annotate(tk, (df.loc[tk, "score"], z[tk]), xytext=(dx, dy), textcoords="offset points",
                    fontsize=9, color=TEXT, ha="left" if dx > 0 else "right", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none", alpha=0.85))
    ax.set_xlim(0, 100)
    ax.set_ylim(-3.5, 16)
    ax.set_xlabel("Credit-strength score (this project)")
    ax.set_ylabel("Altman Z''-score (clipped at -3 and 16)")
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title("The scorecard agrees with Altman Z'' on most companies", loc="left",
                 fontsize=12, fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


def segment_heatmap(df: pd.DataFrame, pct: pd.DataFrame, names: dict[int, str], path: Path):
    """Median percentile score of each ratio within each segment."""
    seg = df["segment"]
    med = pct.groupby(seg).median()[list(RATIOS)]
    counts = seg.value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(11, 3.9))
    im = ax.imshow(med.values, cmap=DIVERGING, vmin=0, vmax=100, aspect="auto")
    for i in range(med.shape[0]):
        for j in range(med.shape[1]):
            v = med.values[i, j]
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=9.5,
                    color=SURFACE if (v < 15 or v > 85) else TEXT)
    ax.set_xticks(range(med.shape[1]), [PRETTY[c] for c in med.columns], rotation=30, ha="right")
    ax.set_yticks(range(med.shape[0]),
                  [f"{s}. {names[s]} ({counts[s]})" for s in med.index])
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-0.5, med.shape[1]), minor=True)
    ax.set_yticks(np.arange(-0.5, med.shape[0]), minor=True)
    ax.grid(which="minor", color=SURFACE, linewidth=2)
    ax.tick_params(which="minor", length=0)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label("Median percentile (higher = stronger credit)", color=TEXT_2, fontsize=9)
    cb.outline.set_visible(False)
    ax.set_title("What defines each segment: median percentile on each ratio", loc="left",
                 fontsize=12, fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


def k_selection(ksel: pd.DataFrame, chosen: int, path: Path):
    """Silhouette and bootstrap stability by number of clusters (two panels, no dual axis)."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharex=True)
    for ax, col, title in [
        (axes[0], "silhouette", "Separation (silhouette score)"),
        (axes[1], "stability_ari", "Stability (median bootstrap ARI)"),
    ]:
        ax.plot(ksel["k"], ksel[col], color=BLUE, lw=2, marker="o", ms=7, mec=SURFACE, mew=1.5)
        row = ksel.set_index("k").loc[chosen]
        ax.scatter([chosen], [row[col]], s=90, color=ORANGE, zorder=4, edgecolor=SURFACE, lw=1.5)
        ax.annotate(f"k = {chosen}", (chosen, row[col]), xytext=(8, 6), textcoords="offset points",
                    fontsize=9.5, color=TEXT)
        ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlabel("Number of segments (k)")
        ax.set_ylim(0, 1 if col == "stability_ari" else max(0.5, ksel[col].max() * 1.2))
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
