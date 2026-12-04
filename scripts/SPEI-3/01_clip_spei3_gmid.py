"""Clip the GMID best-fit SPEI-3 (or, with --scale 6, SPEI-6) stack to Afghanistan and replace infinite values.

Input
    data/input/GMID/bestfit/SPEI-NN/gmid_bestfit_mon_spei_NN_YYYY_AFG.nc   (output of scripts/00_download_gmid_spei.py:
                                                                           yearly files, 0.1 deg, bbox subsets; NN = 03 or 06)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp

Output (data/interim/SPEI-<scale>_GMID_AFG_clipped/)
    gmid_bestfit_speiNN_YYYYMMDD_AFG.tif   one raster per month (day = 01; float32, nodata = NaN, north-up)
    clip_log.csv                           one row per month: valid / outside cells, replaced +-inf, extremes, min / max
    nonfinite_cells.csv                    every replaced +-inf cell (month, row, col, lon, lat, old and new value)
    qa/neg_inf_count.tif, qa/pos_inf_count.tif   number of months per pixel with -inf / +inf (uint16, nodata 65535)

Method
    - Mask to the ADM0 boundary with all_touched=True and crop to its extent, as in GDO step 01. Border districts keep
      their partially covered pixels; fractional coverage is handled later in the zonal statistics.
    - GMID keeps +-inf on purpose for values outside the range of the fitted distribution (Noguera et al. 2026).
      With best-fit they occur in about 1 % of pixel-months, mostly in the worst drought years and after the
      1980-2020 calibration period. They are replaced as suggested by Vicente-Serrano et al. (2025):
          -inf -> -2.88 (default --neg-inf-value; must stay <= -1.5 so the month still counts as drought)
          +inf -> +2.88 (default --pos-inf-value)
      Every replaced cell is logged.
    - Finite values beyond +-2.88 (down to about -29) are kept as published. Drought months and events only use the
      -1.5 threshold, where this makes no difference. For intensity-based indicators (mean SPEI, severity sums), use
      --clamp to cap all values to [--neg-inf-value, --pos-inf-value].
    - NaN inside the boundary (none found so far) stays NaN and is logged as missing.
    - Time stamps: GMID uses month ends (e.g. 2024-01-31); output names use the first of the month, as for GDO.
    - Checks: a complete, gap-free monthly series from --start to --end, and one grid in all input files.
    - No aridity mask or flag is applied (decision 2026-12-03, see documentation/research/C_gmid_best_fit_spei.md).

Usage
    python scripts/SPEI-3/01_clip_spei3_gmid.py
    python scripts/SPEI-3/01_clip_spei3_gmid.py --overwrite
    python scripts/SPEI-3/01_clip_spei3_gmid.py --overwrite --clamp
    python scripts/SPEI-3/01_clip_spei3_gmid.py --scale 6        # GMID SPEI-6, input for SPEI-3/02 --scale 6
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from rasterio.features import geometry_mask
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[2]
VERSION = "bestfit"
DEFAULT_BOUNDARY = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_START, DEFAULT_END = "1995-01", "2024-12"
INF_VALUE = 2.88  # z for a 500-year return period
DROUGHT_THRESHOLD = -1.5
U16_NODATA = 65535


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scale", type=int, choices=(3, 6), default=3, help="SPEI time scale in months (default 3)")
    p.add_argument("--input-dir", type=Path, help="default data/input/GMID/bestfit/SPEI-<scale, 2 digits>")
    p.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    p.add_argument("--output-dir", type=Path, help="default data/interim/SPEI-<scale>_GMID_AFG_clipped")
    p.add_argument("--start", default=DEFAULT_START, help=f"first month YYYY-MM (default {DEFAULT_START})")
    p.add_argument("--end", default=DEFAULT_END, help=f"last month YYYY-MM (default {DEFAULT_END})")
    p.add_argument("--neg-inf-value", type=float, default=-INF_VALUE, help=f"replaces -inf (default {-INF_VALUE})")
    p.add_argument("--pos-inf-value", type=float, default=INF_VALUE, help=f"replaces +inf (default {INF_VALUE})")
    p.add_argument("--clamp", action="store_true",
                   help="also cap finite values to [--neg-inf-value, --pos-inf-value] (for intensity-based indicators)")
    p.add_argument("--overwrite", action="store_true", help="replace existing outputs")
    args = p.parse_args()
    if args.neg_inf_value > DROUGHT_THRESHOLD:
        sys.exit(f"ERROR: --neg-inf-value must be <= {DROUGHT_THRESHOLD}, otherwise -inf cells would no longer count as drought")
    if args.pos_inf_value <= 0:
        sys.exit("ERROR: --pos-inf-value must be > 0")
    args.input_dir = args.input_dir or ROOT / "data" / "input" / "GMID" / VERSION / f"SPEI-{args.scale:02d}"
    args.output_dir = args.output_dir or ROOT / "data" / "interim" / f"SPEI-{args.scale}_GMID_AFG_clipped"
    args.input_pattern = f"gmid_{VERSION}_mon_spei_{args.scale:02d}_*_AFG.nc"
    args.output_prefix = f"gmid_{VERSION}_spei{args.scale:02d}"
    return args


def load_stack(input_dir: Path, pattern: str, start: str, end: str) -> xr.DataArray:
    files = sorted(input_dir.glob(pattern))
    if not files:
        sys.exit(f"ERROR: no files matching {pattern} in {input_dir}")
    parts, grid, sources = [], None, []
    for f in files:
        with xr.open_dataset(f) as ds:
            da = ds["spei"].load()
            src = ds.attrs.get("SOURCE_FILE", f.name)
        if grid is None:
            grid = (da.lat.values, da.lon.values)
        elif not (np.array_equal(da.lat.values, grid[0]) and np.array_equal(da.lon.values, grid[1])):
            sys.exit(f"ERROR: {f.name} is on a different grid than {files[0].name}")
        parts.append(da)
        sources += [src] * da.sizes["time"]
    stack = xr.concat(parts, "time")
    stack = stack.assign_coords(source_file=("time", sources))
    stack = stack.sel(time=slice(start, end))

    months = pd.DatetimeIndex(stack.time.values).to_period("M")
    expected = pd.period_range(start, end, freq="M")
    if len(months) != len(expected) or (months != expected).any():
        missing = sorted(set(expected) - set(months))
        sys.exit(f"ERROR: series {start}..{end} incomplete or out of order; missing e.g. {[str(m) for m in missing[:5]]}")
    print(f"Series check OK: {len(months)} consecutive months {start} to {end} from {len(files)} file(s)")
    return stack.sortby("lat", ascending=False)  # north-up for GeoTIFF


def grid_transform(lat: np.ndarray, lon: np.ndarray):
    dlon, dlat = np.diff(lon), -np.diff(lat)
    if not (np.allclose(dlon, dlon[0]) and np.allclose(dlat, dlat[0]) and np.isclose(dlon[0], dlat[0])):
        sys.exit("ERROR: input grid is not regular")
    res = float(dlon[0])
    return from_origin(lon[0] - res / 2, lat[0] + res / 2, res, res), res


def write_tif(path: Path, data: np.ndarray, transform, dtype: str, nodata, tags: dict) -> None:
    profile = dict(driver="GTiff", height=data.shape[0], width=data.shape[1], count=1, dtype=dtype,
                   crs="EPSG:4326", transform=transform, nodata=nodata, compress="deflate",
                   predictor=3 if dtype.startswith("float") else 2)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data.astype(dtype), 1)
        dst.update_tags(**tags)


def main() -> None:
    args = parse_args()
    out_dir, prefix = args.output_dir, args.output_prefix
    if out_dir.exists() and any(out_dir.glob(f"{prefix}_*_AFG.tif")) and not args.overwrite:
        sys.exit(f"{out_dir} already has outputs (use --overwrite to redo)")
    (out_dir / "qa").mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{prefix}_*_AFG.tif"):
        old.unlink()  # avoid leftovers from an earlier run with another period

    stack = load_stack(args.input_dir, args.input_pattern, args.start, args.end)
    lat, lon = stack.lat.values, stack.lon.values
    transform, res = grid_transform(lat, lon)

    adm0 = gpd.read_file(args.boundary)
    if adm0.crs is not None and adm0.crs.to_epsg() != 4326:
        adm0 = adm0.to_crs(4326)
    inside_full = geometry_mask(adm0.geometry, out_shape=(len(lat), len(lon)), transform=transform,
                                all_touched=True, invert=True)
    rows, cols = np.where(inside_full.any(1))[0], np.where(inside_full.any(0))[0]
    r0, r1, c0, c1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    inside = inside_full[r0:r1, c0:c1]
    out_transform = transform * rasterio.Affine.translation(c0, r0)
    lat_c, lon_c = lat[r0:r1], lon[c0:c1]
    print(f"Grid: {inside.shape[1]} x {inside.shape[0]} pixels at {res:g} deg, {int(inside.sum())} inside Afghanistan")

    data = stack.values[:, r0:r1, c0:c1].astype(np.float64)
    data[:, ~inside] = np.nan
    times = pd.DatetimeIndex(stack.time.values)
    sources = stack.source_file.values

    base_tags = {
        "SOURCE_DATASET": f"GMID {VERSION} monthly SPEI-{args.scale:02d} (Noguera et al. 2026), "
                          "https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b",
        "CALIBRATION_PERIOD": "1980-2020",
        "CLIPPED_TO": f"Afghanistan ADM0 ({args.boundary.name}), all_touched=True",
        "NEG_INF_REPLACED_BY": str(args.neg_inf_value),
        "POS_INF_REPLACED_BY": str(args.pos_inf_value),
        "FINITE_VALUES_CLAMPED": str(args.clamp),
    }

    log_rows, cell_rows = [], []
    neg_count = np.zeros(inside.shape, dtype=np.uint16)
    pos_count = np.zeros(inside.shape, dtype=np.uint16)
    for i, t in enumerate(times):
        band = data[i]
        neg, pos = np.isneginf(band), np.isposinf(band)
        for cells, new in ((neg, args.neg_inf_value), (pos, args.pos_inf_value)):
            for r, c in zip(*np.where(cells)):
                cell_rows.append([f"{t:%Y-%m}", r, c, round(float(lon_c[c]), 4), round(float(lat_c[r]), 4),
                                  band[r, c], new])
        band[neg] = args.neg_inf_value
        band[pos] = args.pos_inf_value
        neg_count += neg
        pos_count += pos

        finite_in = np.isfinite(band) & inside
        below = int((band[finite_in] < args.neg_inf_value).sum())  # finite extremes (counted before --clamp)
        above = int((band[finite_in] > args.pos_inf_value).sum())
        if args.clamp:
            np.clip(band, args.neg_inf_value, args.pos_inf_value, out=band, where=finite_in)
        missing = int((np.isnan(band) & inside).sum())

        name = f"{prefix}_{t:%Y%m}01_AFG.tif"
        write_tif(out_dir / name, band.astype(np.float32), out_transform, "float32", np.nan, {
            **base_tags, "MONTH": f"{t:%Y-%m}", "SOURCE_FILE": str(sources[i]),
            "NEG_INF_CELLS": str(int(neg.sum())), "POS_INF_CELLS": str(int(pos.sum())),
        })
        vals = band[finite_in]
        log_rows.append([f"{t:%Y-%m}", sources[i], name, int(finite_in.sum()), missing, int((~inside).sum()),
                         int(neg.sum()), int(pos.sum()), below, above,
                         round(float(vals.min()), 3), round(float(vals.max()), 3)])

    with open(out_dir / "clip_log.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "source_file", "output_file", "valid_cells", "missing_inside", "outside_cells",
                    "neg_inf_replaced", "pos_inf_replaced", f"finite_below_{args.neg_inf_value}",
                    f"finite_above_{args.pos_inf_value}", "min", "max"])
        w.writerows(log_rows)
    with open(out_dir / "nonfinite_cells.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "row", "col", "lon", "lat", "original_value", "new_value"])
        w.writerows(cell_rows)

    qa_tags = {**base_tags, "PERIOD": f"{args.start} to {args.end}", "MONTHS": str(len(times))}
    for arr, fname in ((neg_count, "neg_inf_count.tif"), (pos_count, "pos_inf_count.tif")):
        write_tif(out_dir / "qa" / fname, np.where(inside, arr, U16_NODATA), out_transform, "uint16", U16_NODATA, qa_tags)

    n_px, n_t = int(inside.sum()), len(times)
    n_neg, n_pos = int(neg_count[inside].sum()), int(pos_count[inside].sum())
    print(f"Written {n_t} monthly rasters to {out_dir}")
    print(f"-inf -> {args.neg_inf_value}: {n_neg} pixel-months ({n_neg / (n_px * n_t):.2%}), "
          f"in {int((neg_count[inside] > 0).sum())} of {n_px} pixels")
    print(f"+inf -> {args.pos_inf_value}: {n_pos} pixel-months ({n_pos / (n_px * n_t):.2%}), "
          f"in {int((pos_count[inside] > 0).sum())} of {n_px} pixels")
    print(f"Finite values beyond +-{INF_VALUE}: {sum(r[8] + r[9] for r in log_rows)} pixel-months "
          f"({'clamped' if args.clamp else 'kept'})")
    print(f"Missing (NaN) inside Afghanistan: {sum(r[4] for r in log_rows)} pixel-months")


if __name__ == "__main__":
    main()
