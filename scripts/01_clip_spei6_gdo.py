"""Clip the global GDO SPEI-6 monthly GeoTIFFs to the Afghanistan ADM0 boundary.

Input
    data/input/SPEI-6/spe06_m_gdo_YYYYMMDD_m_100_z0N.tif   (360 global monthly rasters, 0.25 deg; z01 or z02 run)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp

Output (data/interim/SPEI-6_AFG_clipped/)
    spe06_m_gdo_YYYYMMDD_AFG.tif   one clipped raster per month (float32, nodata = NaN)
    clip_log.csv                   one row per month: valid / NaN / replaced non-finite cells
    nonfinite_cells.csv            every +-inf cell that was replaced (month, row, col, lon, lat, old and new value)

Method
    - Crop to the ADM0 bounding box and set pixels outside the boundary to NaN.
    - all_touched=True keeps every pixel that touches the boundary, so border districts keep
      their partially covered pixels. Fractional coverage is handled later in the zonal
      statistics (exactextract), not here.
    - -inf cells are set to a floor value (default -3.0) and logged. They occur at the core of
      extreme droughts (neighbouring cells -4 to -7): the water balance lies below the range the
      fitted distribution can express. As NaN they would count as missing months and split
      drought events at their peak. Any value <= -1.5 is treated the same in event detection;
      the floor only keeps means finite.
    - +inf cells (none found so far) are set to NaN and logged.
    - Values are stored as float32 (source is float64; the extra precision is meaningless for SPEI).
    - The script checks that the months form a complete, gap-free monthly series.

Usage
    python scripts/01_clip_spei6_gdo.py
    python scripts/01_clip_spei6_gdo.py --overwrite
    python scripts/01_clip_spei6_gdo.py --overwrite --neg-inf-floor -2.5
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.mask import mask

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = ROOT / "data" / "input" / "SPEI-6"
DEFAULT_BOUNDARY = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "interim" / "SPEI-6_AFG_clipped"

# GDO serves two processing runs: _z01 (May 2025) and _z02 (Dec 2025, used for 18 months in 2024-25).
# Both are UPDATE_STATUS=final, product version 1.0.0, same grid. Each month must exist in only one run.
FILE_PATTERN = re.compile(r"spe06_m_gdo_(\d{8})_m_100_(z\d{2})\.tif$")
EXPECTED_START = date(1996, 1, 1)
EXPECTED_END = date(2025, 12, 1)
NEG_INF_FLOOR = -3.0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    p.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.add_argument("--overwrite", action="store_true", help="re-clip months that already have an output file")
    p.add_argument("--neg-inf-floor", type=float, default=NEG_INF_FLOOR,
                   help=f"value that replaces -inf cells (default {NEG_INF_FLOOR})")
    args = p.parse_args()
    if args.neg_inf_floor > -1.5:
        sys.exit("ERROR: --neg-inf-floor must be <= -1.5, otherwise -inf cells would no longer count as drought")
    return args


def find_inputs(input_dir: Path) -> list[tuple[date, Path]]:
    by_month: dict[date, list[Path]] = {}
    for f in sorted(input_dir.glob("*.tif")):
        m = FILE_PATTERN.search(f.name)
        if m:
            d = m.group(1)
            by_month.setdefault(date(int(d[:4]), int(d[4:6]), int(d[6:])), []).append(f)
    dupes = {d: fs for d, fs in by_month.items() if len(fs) > 1}
    if dupes:
        sys.exit("ERROR: month(s) present in more than one processing run: "
                 + "; ".join(f"{d:%Y-%m}: {[f.name for f in fs]}" for d, fs in sorted(dupes.items())))
    files = sorted((d, fs[0]) for d, fs in by_month.items())
    runs = {}
    for _, f in files:
        run = FILE_PATTERN.search(f.name).group(2)
        runs[run] = runs.get(run, 0) + 1
    print("Processing runs: " + ", ".join(f"{k}: {v} months" for k, v in sorted(runs.items())))
    return files


def expected_months(start: date, end: date) -> list[date]:
    months, y, m = [], start.year, start.month
    while (y, m) <= (end.year, end.month):
        months.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


def check_series(files: list[tuple[date, Path]]) -> None:
    found = [d for d, _ in files]
    expected = expected_months(EXPECTED_START, EXPECTED_END)
    missing = sorted(set(expected) - set(found))
    extra = sorted(set(found) - set(expected))
    if missing:
        sys.exit(f"ERROR: {len(missing)} month(s) missing, e.g. {[m.isoformat() for m in missing[:5]]}")
    if extra:
        print(f"WARNING: {len(extra)} file(s) outside {EXPECTED_START}..{EXPECTED_END} will also be clipped")
    print(f"Series check OK: {len(expected)} consecutive months {EXPECTED_START:%Y-%m} to {EXPECTED_END:%Y-%m}")


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    files = find_inputs(args.input_dir)
    if not files:
        sys.exit(f"ERROR: no SPEI-6 files found in {args.input_dir}")
    check_series(files)

    adm0 = gpd.read_file(args.boundary)
    with rasterio.open(files[0][1]) as src:
        raster_crs = src.crs
    if adm0.crs != raster_crs:
        adm0 = adm0.to_crs(raster_crs)
    shapes = list(adm0.geometry)

    log_rows, nonfinite_rows = [], []
    reference_grid = None  # (transform, shape) of the first clipped month, to check all months align

    for i, (month, path) in enumerate(files, 1):
        out_path = args.output_dir / f"spe06_m_gdo_{month:%Y%m%d}_AFG.tif"
        if out_path.exists() and not args.overwrite:
            print(f"[{i:3d}/{len(files)}] {month:%Y-%m} exists, skipped")
            continue

        with rasterio.open(path) as src:
            clipped, transform = mask(src, shapes, crop=True, all_touched=True, filled=True, nodata=np.nan)
            profile = src.profile.copy()
            tags = src.tags()

        band = clipped[0].astype(np.float64)
        outside = np.isnan(band)  # outside the boundary, or NaN in the source

        # +-inf cells inside the boundary: log, then -inf -> floor, +inf -> NaN
        neg_inf = np.isneginf(band)
        pos_inf = np.isposinf(band)
        for cells, new_value in ((neg_inf, args.neg_inf_floor), (pos_inf, np.nan)):
            for r, c in zip(*np.where(cells)):
                lon, lat = rasterio.transform.xy(transform, r, c)
                nonfinite_rows.append([month.isoformat(), r, c, round(lon, 4), round(lat, 4), band[r, c], new_value])
        band[neg_inf] = args.neg_inf_floor
        band[pos_inf] = np.nan
        n_neg, n_pos = int(neg_inf.sum()), int(pos_inf.sum())

        if reference_grid is None:
            reference_grid = (transform, band.shape)
        elif (transform, band.shape) != reference_grid:
            sys.exit(f"ERROR: {path.name} does not align with the first month's grid")

        profile.update(
            driver="GTiff",
            dtype="float32",
            nodata=np.nan,
            width=band.shape[1],
            height=band.shape[0],
            transform=transform,
            compress="deflate",
            predictor=3,
            tiled=False,
            blockxsize=None,
            blockysize=None,
        )
        with rasterio.open(out_path, "w", **profile) as dst:
            dst.write(band.astype(np.float32), 1)
            dst.update_tags(**tags)
            dst.update_tags(
                CLIPPED_TO="Afghanistan ADM0 (" + args.boundary.name + ")",
                CLIP_ALL_TOUCHED="True",
                NEG_INF_SET_TO_FLOOR=f"{n_neg} (floor {args.neg_inf_floor})",
                POS_INF_SET_TO_NAN=str(n_pos),
                SOURCE_FILE=path.name,
            )

        n_valid = int(np.isfinite(band).sum())
        log_rows.append([month.isoformat(), path.name, out_path.name, n_valid, int(outside.sum()), n_neg, n_pos])
        flag = f"  <- {n_neg} -inf set to {args.neg_inf_floor}" if n_neg else ""
        flag += f"  <- {n_pos} +inf set to NaN" if n_pos else ""
        print(f"[{i:3d}/{len(files)}] {month:%Y-%m} valid={n_valid}{flag}")

    if log_rows:
        with open(args.output_dir / "clip_log.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["month", "source_file", "output_file", "valid_cells", "nan_cells",
                        "neg_inf_set_to_floor", "pos_inf_set_to_nan"])
            w.writerows(log_rows)
        with open(args.output_dir / "nonfinite_cells.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["month", "row", "col", "lon", "lat", "original_value", "new_value"])
            w.writerows(nonfinite_rows)

        valid_counts = {r[3] for r in log_rows}
        print(f"\nDone: {len(log_rows)} month(s) written to {args.output_dir}")
        print(f"Grid: {reference_grid[1][1]} x {reference_grid[1][0]} pixels")
        print(f"Valid cells per month: {min(valid_counts)}-{max(valid_counts)}")
        print(f"Non-finite cells replaced: {len(nonfinite_rows)} in "
              f"{len({r[0] for r in nonfinite_rows})} month(s), see nonfinite_cells.csv")
    else:
        print("\nNothing to do (all outputs exist; use --overwrite to redo).")


if __name__ == "__main__":
    main()
