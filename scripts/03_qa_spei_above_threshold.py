"""QA: mask pixels where SPEI-6 is above a high threshold (default 3), to check whether very dry
pixels (e.g. the south-western deserts) produce implausible values that distort the drought analysis.

Background
    In hyper-arid pixels the water balance is close to zero, so the distribution fitted by GDO can
    be unstable and produce extreme standardised values. SPEI-6 > 3 should occur in about 0.13 % of
    pixel-months if the index were standard normal. Pixels that exceed it are candidates for
    unstable fitting (or for very small absolute anomalies in near-rainless months).

Input
    data/interim/SPEI-6_AFG_clipped/spe06_m_gdo_YYYYMMDD_AFG.tif   (output of 01_clip_spei6_gdo.py)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp, afg_admin1.shp

Output (label = "above_3" for the default threshold)
    data/interim/qa/SPEI-6_<label>_month_count.tif   uint16, months with SPEI-6 > threshold per pixel.
                                                    65535 = outside Afghanistan.
    data/interim/qa/SPEI-6_<label>_mask.tif          uint8, 1 = at least one month above threshold,
                                                    0 = never, 255 = outside Afghanistan.
    data/interim/qa/SPEI-6_<label>_cells.csv         every pixel-month above the threshold
    data/interim/qa/SPEI-6_<label>_pixel_summary.csv one row per flagged pixel: location, province,
                                                    months above threshold, max value, and its
                                                    drought month count (SPEI-6 <= -1.5) for comparison
    results/figures/qa/SPEI-6_<label>_month_count.png  map for a quick visual check

"Inside Afghanistan" uses the same all_touched=True rule as the clip. Province is taken at the
pixel centre (border pixels whose centre lies outside the ADM1 polygons get the nearest province).

Usage
    python scripts/03_qa_spei_above_threshold.py
    python scripts/03_qa_spei_above_threshold.py --threshold 2.5
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from rasterio.features import geometry_mask
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_DIR = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp"
DEFAULT_INPUT_DIR = ROOT / "data" / "interim" / "SPEI-6_AFG_clipped"
DEFAULT_ADM0 = BOUNDARY_DIR / "afg_admin0.shp"
DEFAULT_ADM1 = BOUNDARY_DIR / "afg_admin1.shp"
DEFAULT_QA_DIR = ROOT / "data" / "interim" / "qa"
DEFAULT_FIG_DIR = ROOT / "results" / "figures" / "qa"

EXPECTED_MONTHS = 360
DROUGHT_THRESHOLD = -1.5
OUTSIDE_COUNT = 65535
OUTSIDE_MASK = 255


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    p.add_argument("--adm0", type=Path, default=DEFAULT_ADM0)
    p.add_argument("--adm1", type=Path, default=DEFAULT_ADM1)
    p.add_argument("--qa-dir", type=Path, default=DEFAULT_QA_DIR)
    p.add_argument("--fig-dir", type=Path, default=DEFAULT_FIG_DIR)
    p.add_argument("--threshold", type=float, default=3.0,
                   help="flag pixel-months with SPEI-6 strictly above this value (default 3.0)")
    return p.parse_args()


def province_at(points: list[Point], adm1: gpd.GeoDataFrame) -> list[str]:
    pts = gpd.GeoDataFrame(geometry=points, crs=adm1.crs)
    # Nearest in a metric CRS, so pixels whose centre falls just outside the border still get a name
    joined = gpd.sjoin_nearest(pts.to_crs(32642), adm1[["adm1_name", "geometry"]].to_crs(32642), how="left")
    joined = joined[~joined.index.duplicated()]
    return joined["adm1_name"].tolist()


def main() -> None:
    args = parse_args()
    label = f"above_{args.threshold:g}"
    files = sorted(args.input_dir.glob("spe06_m_gdo_*_AFG.tif"))
    if len(files) != EXPECTED_MONTHS:
        sys.exit(f"ERROR: expected {EXPECTED_MONTHS} clipped rasters, found {len(files)} in {args.input_dir}")

    with rasterio.open(files[0]) as ref:
        profile, transform, crs, shape = ref.profile.copy(), ref.transform, ref.crs, (ref.height, ref.width)

    above_count = np.zeros(shape, dtype=np.uint16)
    drought_count = np.zeros(shape, dtype=np.uint16)
    valid_count = np.zeros(shape, dtype=np.uint16)
    max_value = np.full(shape, -np.inf)
    cell_rows = []
    for f in files:
        month = f"{f.name[12:16]}-{f.name[16:18]}"
        with rasterio.open(f) as src:
            if (src.height, src.width) != shape or src.transform != transform or src.crs != crs:
                sys.exit(f"ERROR: {f.name} does not align with {files[0].name}")
            data = src.read(1).astype(np.float64)
        valid = np.isfinite(data)
        above = valid & (data > args.threshold)
        above_count += above.astype(np.uint16)
        drought_count += (valid & (data <= DROUGHT_THRESHOLD)).astype(np.uint16)
        valid_count += valid.astype(np.uint16)
        max_value = np.where(valid, np.maximum(max_value, data), max_value)
        for r, c in zip(*np.where(above)):
            lon, lat = rasterio.transform.xy(transform, r, c)
            cell_rows.append([month, int(r), int(c), round(lon, 4), round(lat, 4), round(float(data[r, c]), 3)])

    adm0 = gpd.read_file(args.adm0).to_crs(crs)
    adm1 = gpd.read_file(args.adm1).to_crs(crs)
    inside = geometry_mask(adm0.geometry, out_shape=shape, transform=transform, invert=True, all_touched=True)
    flagged = inside & (above_count > 0)

    # Rasters
    args.qa_dir.mkdir(parents=True, exist_ok=True)
    tags = dict(
        THRESHOLD=f"SPEI-6 > {args.threshold:g}",
        PERIOD="Jan 1996 - Dec 2025",
        TOTAL_MONTHS=str(len(files)),
        SOURCE_DIR=str(args.input_dir.relative_to(ROOT)) if args.input_dir.is_relative_to(ROOT) else str(args.input_dir),
    )
    out_count = args.qa_dir / f"SPEI-6_{label}_month_count.tif"
    p = profile.copy()
    p.update(dtype="uint16", nodata=OUTSIDE_COUNT, compress="deflate", predictor=2, count=1)
    with rasterio.open(out_count, "w", **p) as dst:
        dst.write(np.where(inside, above_count, OUTSIDE_COUNT).astype(np.uint16), 1)
        dst.update_tags(DESCRIPTION=f"Number of months with SPEI-6 > {args.threshold:g} per pixel",
                        OUTSIDE_AFG_NODATA=str(OUTSIDE_COUNT), **tags)
    out_mask = args.qa_dir / f"SPEI-6_{label}_mask.tif"
    p = profile.copy()
    p.update(dtype="uint8", nodata=OUTSIDE_MASK, compress="deflate", predictor=2, count=1)
    with rasterio.open(out_mask, "w", **p) as dst:
        dst.write(np.where(inside, flagged.astype(np.uint8), OUTSIDE_MASK).astype(np.uint8), 1)
        dst.update_tags(DESCRIPTION=f"1 = SPEI-6 > {args.threshold:g} in at least one month, 0 = never",
                        OUTSIDE_AFG_NODATA=str(OUTSIDE_MASK), **tags)

    # Tables
    out_cells = args.qa_dir / f"SPEI-6_{label}_cells.csv"
    with open(out_cells, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "row", "col", "lon", "lat", "spei6"])
        w.writerows(cell_rows)

    rows, cols = np.where(flagged)
    lonlat = [rasterio.transform.xy(transform, r, c) for r, c in zip(rows, cols)]
    provinces = province_at([Point(x, y) for x, y in lonlat], adm1) if len(rows) else []
    months_by_pixel: dict[tuple[int, int], list[str]] = {}
    for m, r, c, *_ in cell_rows:
        months_by_pixel.setdefault((r, c), []).append(m)
    out_summary = args.qa_dir / f"SPEI-6_{label}_pixel_summary.csv"
    with open(out_summary, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["row", "col", "lon", "lat", "adm1_name", "months_above", "months_above_list", "max_spei6",
                    "drought_months_le_-1.5", "valid_months", "drought_month_share"])
        for (r, c), (lon, lat), prov in zip(zip(rows, cols), lonlat, provinces):
            w.writerow([int(r), int(c), round(lon, 4), round(lat, 4), prov, int(above_count[r, c]),
                        " ".join(months_by_pixel[(int(r), int(c))]), round(float(max_value[r, c]), 3),
                        int(drought_count[r, c]), int(valid_count[r, c]),
                        round(drought_count[r, c] / valid_count[r, c], 4)])

    # Map: 0 months in neutral grey, 1..max in one sequential hue
    args.fig_dir.mkdir(parents=True, exist_ok=True)
    out_png = args.fig_dir / f"SPEI-6_{label}_month_count.png"
    n_max = max(int(above_count[inside].max()), 1)
    blues = plt.get_cmap("Blues")(np.linspace(0.4, 0.95, n_max))
    cmap = ListedColormap(np.vstack([[0.90, 0.90, 0.90, 1.0], blues]))
    norm = BoundaryNorm(np.arange(-0.5, n_max + 1), cmap.N)
    left, bottom, right, top = rasterio.transform.array_bounds(shape[0], shape[1], transform)
    fig, ax = plt.subplots(figsize=(9, 6.5))
    img = ax.imshow(np.ma.masked_where(~inside, above_count), extent=(left, right, bottom, top),
                    cmap=cmap, norm=norm, interpolation="nearest")
    adm1.boundary.plot(ax=ax, color="white", linewidth=0.4)
    adm0.boundary.plot(ax=ax, color="black", linewidth=0.8)
    cb = fig.colorbar(img, ax=ax, shrink=0.75, ticks=range(n_max + 1))
    cb.set_label(f"months with SPEI-6 > {args.threshold:g} (of {len(files)})")
    ax.set_title(f"GDO SPEI-6 above {args.threshold:g}, Afghanistan 1996–2025\n"
                 f"{int(flagged.sum())} of {int(inside.sum())} pixels flagged, "
                 f"{len(cell_rows)} pixel-months in {len({r[0] for r in cell_rows})} months")
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)

    # Report
    n_inside_months = int(valid_count[inside].sum())
    print(f"Threshold: SPEI-6 > {args.threshold:g}")
    print(f"Pixel-months above threshold: {len(cell_rows)} of {n_inside_months} "
          f"({len(cell_rows) / n_inside_months:.3%}; standard normal would give "
          f"{0.5 * math.erfc(args.threshold / math.sqrt(2)):.3%})")
    print(f"Pixels flagged: {int(flagged.sum())} of {int(inside.sum())}")
    if cell_rows:
        months = sorted({r[0] for r in cell_rows})
        print(f"Months involved: {', '.join(months)}")
        share = drought_count / np.maximum(valid_count, 1)
        unflagged = inside & ~flagged
        print(f"Drought month share (SPEI-6 <= {DROUGHT_THRESHOLD}): flagged pixels mean {share[flagged].mean():.2%}, "
              f"other pixels mean {share[unflagged].mean():.2%}")
        print("Flagged pixels per province: " + ", ".join(
            f"{p}: {provinces.count(p)}" for p in sorted(set(provinces), key=lambda p: -provinces.count(p))))
    print(f"\nWritten:\n  {out_count}\n  {out_mask}\n  {out_cells}\n  {out_summary}\n  {out_png}")


if __name__ == "__main__":
    main()
