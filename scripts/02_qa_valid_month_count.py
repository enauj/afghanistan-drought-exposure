"""QA: count the valid SPEI-6 months per pixel, to see whether GDO masks any pixels (e.g. deserts).

Input
    data/interim/SPEI-6_AFG_clipped/spe06_m_gdo_YYYYMMDD_AFG.tif   (output of 01_clip_spei6_gdo.py)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp

Output
    data/interim/qa/SPEI-6_valid_month_count.tif   uint16, number of valid months per pixel.
                                                   0 = never valid; 65535 = outside Afghanistan.
    data/interim/qa/SPEI-6_valid_month_count_summary.csv   pixel count per valid-month value
    results/figures/qa/SPEI-6_valid_month_count.png        map for a quick visual check

A month is valid when the value is finite and not the raster's nodata value (same rule as the
Myanmar recurrence script). "Inside Afghanistan" uses the same all_touched=True rule as the clip,
so a pixel that is NaN in every month inside the boundary shows up as 0, not as nodata.

Usage
    python scripts/02_qa_valid_month_count.py
    python scripts/02_qa_valid_month_count.py --min-valid 300
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import geometry_mask

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = ROOT / "data" / "interim" / "SPEI-6_AFG_clipped"
DEFAULT_BOUNDARY = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_QA_DIR = ROOT / "data" / "interim" / "qa"
DEFAULT_FIG_DIR = ROOT / "results" / "figures" / "qa"

EXPECTED_MONTHS = 360
OUTSIDE = 65535


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    p.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    p.add_argument("--qa-dir", type=Path, default=DEFAULT_QA_DIR)
    p.add_argument("--fig-dir", type=Path, default=DEFAULT_FIG_DIR)
    p.add_argument("--min-valid", type=int, default=300,
                   help="pixels with fewer valid months are flagged (default 300 of 360)")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    files = sorted(args.input_dir.glob("spe06_m_gdo_*_AFG.tif"))
    if len(files) != EXPECTED_MONTHS:
        sys.exit(f"ERROR: expected {EXPECTED_MONTHS} clipped rasters, found {len(files)} in {args.input_dir}")

    with rasterio.open(files[0]) as ref:
        profile, transform, crs, shape = ref.profile.copy(), ref.transform, ref.crs, (ref.height, ref.width)

    valid_count = np.zeros(shape, dtype=np.uint16)
    for f in files:
        with rasterio.open(f) as src:
            if (src.height, src.width) != shape or src.transform != transform or src.crs != crs:
                sys.exit(f"ERROR: {f.name} does not align with {files[0].name}")
            data = src.read(1)
            valid = np.isfinite(data)
            if src.nodata is not None and not np.isnan(src.nodata):
                valid &= data != src.nodata
            valid_count += valid.astype(np.uint16)

    adm0 = gpd.read_file(args.boundary).to_crs(crs)
    inside = geometry_mask(adm0.geometry, out_shape=shape, transform=transform, invert=True, all_touched=True)
    out = np.where(inside, valid_count, OUTSIDE).astype(np.uint16)

    # Raster
    args.qa_dir.mkdir(parents=True, exist_ok=True)
    out_tif = args.qa_dir / "SPEI-6_valid_month_count.tif"
    profile.update(dtype="uint16", nodata=OUTSIDE, compress="deflate", predictor=2, count=1)
    with rasterio.open(out_tif, "w", **profile) as dst:
        dst.write(out, 1)
        dst.update_tags(
            DESCRIPTION="Number of valid (finite) SPEI-6 months per pixel, Jan 1996 - Dec 2025",
            TOTAL_MONTHS=str(len(files)),
            OUTSIDE_AFG_NODATA=str(OUTSIDE),
            SOURCE_DIR=str(args.input_dir.relative_to(ROOT)) if args.input_dir.is_relative_to(ROOT) else str(args.input_dir),
        )

    # Summary table
    counts_inside = valid_count[inside]
    values, n = np.unique(counts_inside, return_counts=True)
    out_csv = args.qa_dir / "SPEI-6_valid_month_count_summary.csv"
    with open(out_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["valid_months", "pixels"])
        w.writerows(zip(values.tolist(), n.tolist()))

    # Map
    args.fig_dir.mkdir(parents=True, exist_ok=True)
    out_png = args.fig_dir / "SPEI-6_valid_month_count.png"
    left, bottom, right, top = rasterio.transform.array_bounds(shape[0], shape[1], transform)
    fig, ax = plt.subplots(figsize=(9, 6.5))
    img = ax.imshow(np.ma.masked_where(~inside, valid_count), extent=(left, right, bottom, top),
                    cmap="viridis", vmin=0, vmax=len(files), interpolation="nearest")
    low = inside & (valid_count < args.min_valid)
    if low.any():
        ax.imshow(np.ma.masked_where(~low, np.ones(shape)), extent=(left, right, bottom, top),
                  cmap="Reds", vmin=0, vmax=1, alpha=0.8, interpolation="nearest")
    adm0.boundary.plot(ax=ax, color="black", linewidth=0.8)
    fig.colorbar(img, ax=ax, shrink=0.75, label=f"valid months (of {len(files)})")
    ax.set_title(f"GDO SPEI-6 valid month count, Afghanistan 1996–2025\n"
                 f"{inside.sum()} pixels, {int(low.sum())} below {args.min_valid} valid months (red)")
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    plt.close(fig)

    # Report
    print(f"Pixels inside Afghanistan: {inside.sum()}")
    print(f"Valid months per pixel: min {counts_inside.min()}, max {counts_inside.max()}, "
          f"mean {counts_inside.mean():.1f}")
    print(f"Pixels with all {len(files)} months valid: {int((counts_inside == len(files)).sum())}")
    print(f"Pixels below {args.min_valid} valid months: {int(low.sum())}")
    print(f"Pixels never valid: {int((counts_inside == 0).sum())}")
    print(f"\nWritten:\n  {out_tif}\n  {out_csv}\n  {out_png}")


if __name__ == "__main__":
    main()
