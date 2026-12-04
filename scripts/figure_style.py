"""Shared presentation-style figures for the drought indicator scripts (step 04 and SPEI-3/02).

All maps use the same class bins (0-20 % in 2.5 % steps, one sequential hue), so figures from different
indices, datasets and seasons can be put side by side on a slide.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors as mcolors  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

BINS = np.arange(0, 22.5, 2.5)
BAR_COLOR = "#c2562b"
NOTE_COLOR = "#555555"
HIGHLIGHT_COLOR = "#ffff00"


def plot_maps(panels: list[tuple[np.ndarray, str, str]], extent: tuple, adm0, adm1, title: str, cbar_label: str,
              footer: str, path: Path, highlight=None, highlight_label: str | None = None) -> None:
    """One map per panel (data in percent, panel title, subtitle) with a shared classed colour bar.
    The panel title gets a third line with the national mean and range of the data.
    highlight: optional GeoDataFrame of polygons drawn with a yellow outline on top, labelled with the
    highlight_label column if given."""
    cmap = plt.get_cmap("OrRd", len(BINS))
    norm = mcolors.BoundaryNorm(BINS, cmap.N, extend="max")
    width = 6.8 * len(panels) + 1.2
    fig, axes = plt.subplots(1, len(panels), figsize=(width, 6.2), layout="constrained", squeeze=False)
    axes = axes[0]
    for ax, (data, head, sub) in zip(axes, panels):
        img = ax.imshow(np.ma.masked_invalid(data), extent=extent, cmap=cmap, norm=norm, interpolation="nearest")
        if adm1 is not None:
            adm1.boundary.plot(ax=ax, color="white", linewidth=0.5)
        if adm0 is not None:
            adm0.boundary.plot(ax=ax, color="#333333", linewidth=0.9)
        if highlight is not None:
            highlight.boundary.plot(ax=ax, color=HIGHLIGHT_COLOR, linewidth=2.2)
            if highlight_label:
                for _, row in highlight.iterrows():
                    pt = row.geometry.representative_point()
                    ax.annotate(row[highlight_label], (pt.x, pt.y), ha="center", va="center", fontsize=9,
                                fontweight="bold", color="black",
                                path_effects=[pe.withStroke(linewidth=2.5, foreground="white")])
        ax.set_axis_off()
        vals = data[np.isfinite(data)]
        ax.set_title(f"{head}\n{sub}\nmean {vals.mean():.1f} %, range {vals.min():.1f}-{vals.max():.1f} %",
                     fontsize=10.5, loc="left")
    cb = fig.colorbar(img, ax=axes, shrink=0.75, ticks=BINS, pad=0.02)
    cb.set_label(cbar_label)
    cb.outline.set_visible(False)
    fig.suptitle(textwrap.fill(title, int(width * 9)), fontsize=14)
    fig.supxlabel(textwrap.fill(footer, int(width * 15)), fontsize=8.5, color=NOTE_COLOR)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_by_month(names: list[str], share: np.ndarray, counted: np.ndarray, expected: float, path: Path, title: str,
                  xlabel: str, footer: str) -> None:
    """Bar chart of the national drought share per end month; months outside the season are drawn lighter."""
    share, counted = np.asarray(share, dtype=float), np.asarray(counted, dtype=bool)
    fig, ax = plt.subplots(figsize=(9, 4.2), layout="constrained")
    x = np.arange(len(names))
    ax.bar(x, share, width=0.75, color=np.where(counted, BAR_COLOR, "#e8b9a3"))
    ax.axhline(expected, color=NOTE_COLOR, linewidth=1, linestyle="--")
    ax.annotate(f"{expected:.1f} %\nexpected", xy=(1, expected), xycoords=("axes fraction", "data"),
                xytext=(4, 0), textcoords="offset points", va="center", ha="left", fontsize=8.5, color=NOTE_COLOR)
    ax.set_xticks(x, names)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("% of pixel-months")
    ax.set_ylim(0, max(share.max() * 1.2, expected * 1.5))
    ax.set_title(title + ("" if counted.all() else "\n(dark bars: counted end months)"), loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5")
    ax.set_axisbelow(True)
    fig.supxlabel(textwrap.fill(footer, 130), fontsize=8, color=NOTE_COLOR)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_by_year(years: list[int], share: np.ndarray, expected: float, path: Path, title: str, ylabel: str,
                 footer: str, n_label: int = 5, reported: dict[int, str] | None = None) -> None:
    """Bar chart of a national yearly share; the n_label highest years are labelled directly.
    reported: {year: 'severe' | 'moderate'} of documented droughts, drawn as a marker row above the bars."""
    share = np.asarray(share, dtype=float)
    fig, ax = plt.subplots(figsize=(11, 4.4), layout="constrained")
    ax.bar(years, share, width=0.75, color=BAR_COLOR)
    ax.axhline(expected, color=NOTE_COLOR, linewidth=1, linestyle="--")
    ax.annotate(f"{expected:.1f} %\nexpected", xy=(1, expected), xycoords=("axes fraction", "data"),
                xytext=(4, 0), textcoords="offset points", va="center", ha="left", fontsize=8.5, color=NOTE_COLOR)
    top = max(share.max() * (1.3 if reported else 1.15), expected * 1.5)
    for i in np.argsort(share)[-n_label:]:
        ax.text(years[i], share[i] + top * 0.015, f"{years[i]}", ha="center", va="bottom", fontsize=8.5,
                color="#333333")
    if reported:
        for kind, face, text in (("severe", "#333333", "reported severe drought (national or regional)"),
                                 ("moderate", "white", "reported moderate or local drought")):
            ys = [y for y in years if reported.get(y) == kind]
            ax.scatter(ys, [top * 0.96] * len(ys), marker="v", s=60, facecolor=face, edgecolor="#333333",
                       linewidth=1, label=text, zorder=3)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.92), frameon=False, fontsize=8.5)
    ax.set_xlim(years[0] - 0.7, years[-1] + 0.7)
    ax.set_ylim(0, top)
    ax.set_ylabel(ylabel)
    ax.set_title(title, loc="left", fontsize=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5")
    ax.set_axisbelow(True)
    fig.supxlabel(footer, fontsize=8, color=NOTE_COLOR)
    fig.savefig(path, dpi=200)
    plt.close(fig)
