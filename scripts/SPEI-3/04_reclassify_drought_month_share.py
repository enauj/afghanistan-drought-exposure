"""Reclassify GMID drought-month share rasters (output of SPEI-3/02_drought_month_share.py) into four classes,
and plot a histogram of the shares with the class bounds.

Class schemes (S_month in percent, upper bound inclusive)
    expected (default, 2026-12-11): multiples of the share expected in a stable climate, E = P(Z <= -1.5) = 6.68 %
        1   S <= 1 x E            (<= 6.68 %)    no more drought months than expected
        2   1 x E   < S <= 1.5 x E (6.68 - 10.02 %)
        3   1.5 x E < S <= 2 x E   (10.02 - 13.36 %)
        4   S > 2 x E             (> 13.36 %)    more than twice as many drought months as expected
    myanmar (until 2026-12-11): the Myanmar S_event classes 0-5 / 5-10 / 10-15 / > 15 %. These were defined for
        months inside >= 3-month events, so they are not comparable with S_month; kept for reproducibility.
    0   nodata (outside Afghanistan / no valid month)

S_month is a ratio of whole months, so exact boundary values occur for round bounds (e.g. 9 / 60 = 15 %). The
classes are therefore computed from the integer count rasters (drought months * 100 vs. bound * valid months), not
from the float32 percent raster, so float rounding cannot push a pixel across a boundary. The expected-frequency
bounds are irrational, so no S_month value can equal them.

Input  (per label, default: SPEI-3_wet_end_12-05_below_-1.5 and SPEI-6_all_months_below_-1.5)
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_count.tif
    data/interim/SPEI-<scale>_indicators/<label>/<label>_valid_month_count.tif
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_percent.tif   (consistency check)

Output
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_class.tif   (scheme "expected")
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_class_myanmar.tif   (scheme "myanmar")
        uint8, values 1-4, nodata 0, embedded colour table (opens styled in QGIS)
    results/figures/GMID/drought_month_share_histogram_<scheme>.png   one panel per label

Usage
    python scripts/SPEI-3/04_reclassify_drought_month_share.py
    python scripts/SPEI-3/04_reclassify_drought_month_share.py --scheme myanmar
    python scripts/SPEI-3/04_reclassify_drought_month_share.py --labels SPEI-3_all_months_below_-1.5
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = ("SPEI-3_wet_end_12-05_below_-1.5", "SPEI-6_all_months_below_-1.5")
EXPECTED = 50 * (1 + math.erf(-1.5 / math.sqrt(2)))  # % of months with SPEI <= -1.5 in a stable climate (6.68)
SCHEMES = {
    "expected": {
        "bounds": (EXPECTED, 1.5 * EXPECTED, 2 * EXPECTED),
        "names": {1: f"<= {EXPECTED:.1f} % (<= 1x expected)", 2: f"{EXPECTED:.1f}-{1.5 * EXPECTED:.1f} % (1-1.5x)",
                  3: f"{1.5 * EXPECTED:.1f}-{2 * EXPECTED:.1f} % (1.5-2x)", 4: f"> {2 * EXPECTED:.1f} % (> 2x expected)"},
        "suffix": "",
    },
    "myanmar": {
        "bounds": (5, 10, 15),
        "names": {1: "0-5 %", 2: "5-10 %", 3: "10-15 %", 4: "> 15 %"},
        "suffix": "_myanmar",
    },
}
NODATA = 0
# Sequential yellow-to-red ramp (ColorBrewer YlOrRd, 4 classes)
COLORS = {1: (255, 255, 178, 255), 2: (254, 204, 92, 255), 3: (253, 141, 60, 255), 4: (227, 26, 28, 255)}
# Histogram bars: sequential blues (ColorBrewer Blues), so the chart does not reuse the map colours
HIST_COLORS = {1: "#c6dbef", 2: "#6baed6", 3: "#2171b5", 4: "#08306b"}
NOTE_COLOR = "#555555"


def reclassify(drought: np.ndarray, valid: np.ndarray, valid_mask: np.ndarray, bounds) -> np.ndarray:
    d = drought.astype(np.int64) * 100
    v = valid.astype(np.int64)
    cls = np.full(drought.shape, 4, dtype=np.uint8)
    for k, b in reversed(list(enumerate(bounds, start=1))):  # highest bound first
        cls[d <= b * v] = k
    cls[~valid_mask] = NODATA
    return cls


def run(label: str, scheme: str) -> dict:
    cfg = SCHEMES[scheme]
    scale = re.match(r"SPEI-(\d+)_", label).group(1)
    folder = ROOT / "data" / "interim" / f"SPEI-{scale}_indicators" / label
    with rasterio.open(folder / f"{label}_drought_month_count.tif") as src:
        drought = src.read(1, masked=True)
        profile = src.profile.copy()
    with rasterio.open(folder / f"{label}_valid_month_count.tif") as src:
        valid = src.read(1, masked=True)
    with rasterio.open(folder / f"{label}_drought_month_share_percent.tif") as src:
        share = src.read(1)

    valid_mask = ~np.ma.getmaskarray(drought) & ~np.ma.getmaskarray(valid) & (valid.filled(0) > 0)
    if not np.array_equal(valid_mask, np.isfinite(share)):
        raise SystemExit(f"{label}: count rasters and percent raster cover different pixels")
    if not np.allclose(drought.filled(0)[valid_mask] / valid.filled(1)[valid_mask] * 100, share[valid_mask], atol=1e-4):
        raise SystemExit(f"{label}: count rasters do not reproduce the percent raster")

    cls = reclassify(drought.filled(0), valid.filled(0), valid_mask, cfg["bounds"])

    out = folder / f"{label}_drought_month_share_class{cfg['suffix']}.tif"
    profile.update(dtype="uint8", nodata=NODATA, count=1, compress="deflate", predictor=2)
    b = cfg["bounds"]
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(cls, 1)
        dst.write_colormap(1, {NODATA: (0, 0, 0, 0), **COLORS})
        dst.update_tags(
            source=f"{label}_drought_month_share_percent.tif (via drought/valid month counts)",
            scheme=scheme,
            classes="; ".join(f"{k}: {n}" for k, n in cfg["names"].items()) + "; 0: nodata",
            boundaries=(f"upper bound inclusive: 1 = [0,{b[0]:.4f}], 2 = ({b[0]:.4f},{b[1]:.4f}], "
                        f"3 = ({b[1]:.4f},{b[2]:.4f}], 4 = ({b[2]:.4f},100]"),
        )

    n = int(valid_mask.sum())
    print(f"{label}  [{scheme}]  ->  {out.relative_to(ROOT)}")
    for k, name in cfg["names"].items():
        c = int((cls == k).sum())
        print(f"    class {k} ({name:>28}): {c:5d} px  {c / n * 100:5.1f} %")
    return {"label": label, "drought": drought.filled(0)[valid_mask], "valid": valid.filled(0)[valid_mask],
            "cls": cls[valid_mask]}


def plot_histograms(results: list[dict], scheme: str, path: Path) -> None:
    """One panel per label: one bar per possible share value (whole months), coloured by class."""
    cfg = SCHEMES[scheme]
    bounds = cfg["bounds"]
    allshare = np.concatenate([r["drought"] / r["valid"] * 100 for r in results])
    xmax = max(allshare.max(), bounds[-1]) + 1.5
    fig, axes = plt.subplots(len(results), 1, figsize=(9, 3.4 * len(results) + 0.9), sharex=True,
                             layout="constrained", squeeze=False)
    for ax, r in zip(axes[:, 0], results):
        n = len(r["cls"])
        valid_months = np.unique(r["valid"])
        if len(valid_months) != 1:
            raise SystemExit(f"{r['label']}: pixels have different valid month counts, bars would not align")
        step = 100 / valid_months[0]
        months, counts = np.unique(r["drought"], return_counts=True)
        x = months * step
        cls_of_bar = [int(np.bincount(r["cls"][r["drought"] == m]).argmax()) for m in months]
        ax.bar(x, counts / n * 100, width=step * 0.8, color=[HIST_COLORS[c] for c in cls_of_bar],
               edgecolor="#8a8a8a", linewidth=0.4)
        for b, tag in zip(bounds, ("1x", "1.5x", "2x") if scheme == "expected" else (None,) * 3):
            ax.axvline(b, color=NOTE_COLOR, linewidth=0.9, linestyle="--")
            ax.annotate(f"{b:.1f} %" + (f"\n{tag} expected" if tag else ""), xy=(b, 1), xycoords=("data", "axes fraction"),
                        xytext=(3, -2), textcoords="offset points", va="top", ha="left", fontsize=8, color=NOTE_COLOR)
        shares = [(r["cls"] == k).mean() * 100 for k in (1, 2, 3, 4)]
        handles = [Patch(facecolor=HIST_COLORS[k], edgecolor="#8a8a8a", linewidth=0.4,
                         label=f"{k}: {cfg['names'][k]}  -  {s:.1f} % of pixels") for k, s in zip((1, 2, 3, 4), shares)]
        ax.legend(handles=handles, loc="upper right", bbox_to_anchor=(1, 0.8), fontsize=8, frameon=False, title="Class", title_fontsize=8.5,
                  alignment="left")
        mean = (r["drought"] / r["valid"] * 100).mean()
        ax.set_title(f"{r['label']}\n{n:,} pixels (0.1 deg), {valid_months[0]} counted months each, mean {mean:.1f} %",
                     loc="left", fontsize=10)
        ax.set_ylabel("% of pixels")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e5e5e5")
        ax.set_axisbelow(True)
        ax.set_xlim(0, xmax)
    axes[-1, 0].set_xlabel("Drought-month share S_month (% of counted months with SPEI <= -1.5)")
    fig.suptitle("Distribution of the GMID drought-month share across Afghanistan, 1995-2024", fontsize=12, x=0.01,
                 ha="left")
    fig.supxlabel(f"One bar per possible value (whole months). Expected share in a stable climate: {EXPECTED:.1f} % "
                  f"(P(Z <= -1.5)). Class scheme: {scheme}.", fontsize=8, color=NOTE_COLOR)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print(f"histogram -> {path.relative_to(ROOT)}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", nargs="+", default=list(DEFAULT_LABELS), help="indicator labels to reclassify")
    p.add_argument("--scheme", choices=list(SCHEMES), default="expected", help="class bounds (default: expected)")
    args = p.parse_args()
    results = [run(label, args.scheme) for label in args.labels]
    plot_histograms(results, args.scheme,
                    ROOT / "results" / "figures" / "GMID" / f"drought_month_share_histogram_{args.scheme}.png")


if __name__ == "__main__":
    main()
