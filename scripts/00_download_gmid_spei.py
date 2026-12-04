"""Download GMID monthly SPEI (best-fit by default) and keep an Afghanistan subset.

GMID (Global Multi-Index Drought, Noguera et al. 2026, UKCEH) is published on the CEDA archive as one
global NetCDF per index, time scale and year (0.1 deg, 12 monthly steps, about 41 MB each):

    https://dap.ceda.ac.uk/eidc/deposits01/f5ce92b0-03e8-4719-82ff-c62e6ebe927b/
        bestfit/monthly/spei/scale_03/best_mon_spei_03_YYYY.nc
        reference/monthly/spei/scale_03/ref_mon_spei_03_YYYY.nc

For each requested scale and year the script downloads the global file, checks its size and MD5 against the
CEDA listing, cuts out the Afghanistan bounding box (plus a buffer) and deletes the global file.

Input
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp   (only its bounding box is used)

Output (data/input/GMID/<version>/SPEI-NN/)
    gmid_<version>_mon_spei_NN_YYYY_AFG.nc   one file per year, 12 months, variable "spei" (float32, nodata = NaN)
    download_log.csv                          one row per year: months, cells, NaN / -inf / +inf counts, min / max

Method
    - Values are kept as published (float64 -> float32). In particular, +-inf cells are NOT replaced here.
      They are frequent in GMID (e.g. ~1,000 of ~6,600 Afghan pixels in Apr 2024 were +inf in SPEI-3) and are
      handled in the clipping step, as for GDO.
    - Subset = Afghanistan ADM0 bounding box + --buffer degrees (pixel centres inside). It is not masked to the
      boundary, so the clipping step can use all_touched like step 01.
    - Time stamps are GMID's month ends (e.g. 2024-01-31). Latitude is ascending (south to north) as in the source.
    - After the downloads, every year file is reopened to check: 12 consecutive months per year, a gap-free series
      over the whole period, and an identical grid in all files.
    - Existing year files are skipped, so an interrupted run can simply be restarted.

Period
    GMID currently ends in Dec 2024. The default 1995-2024 is the last 30 complete years. Note that the GDO
    SPEI-6 run covers 1996-2025.

Usage
    python scripts/00_download_gmid_spei.py                         # SPEI-3 and SPEI-6, best-fit, 1995-2024
    python scripts/00_download_gmid_spei.py --scales 3              # SPEI-3 only
    python scripts/00_download_gmid_spei.py --version reference     # reference (log-logistic) version, for comparison
    python scripts/00_download_gmid_spei.py --start-year 1996 --end-year 2024 --overwrite
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOUNDARY = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "input" / "GMID"

DATASET_PATH = "eidc/deposits01/f5ce92b0-03e8-4719-82ff-c62e6ebe927b"
LISTING_URL = f"https://data.ceda.ac.uk/{DATASET_PATH}"  # append "?json" for a machine-readable listing
DOWNLOAD_URL = f"https://dap.ceda.ac.uk/{DATASET_PATH}"
DOI = "https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b"
FILE_PREFIX = {"bestfit": "best", "reference": "ref"}

GMID_FIRST_YEAR, GMID_LAST_YEAR = 1980, 2024
DEFAULT_START_YEAR, DEFAULT_END_YEAR = 1995, 2024
CHUNK = 1 << 20  # 1 MiB


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scales", type=int, nargs="+", default=[3, 6], help="SPEI time scales in months (default 3 6)")
    p.add_argument("--version", choices=sorted(FILE_PREFIX), default="bestfit", help="GMID version (default bestfit)")
    p.add_argument("--start-year", type=int, default=DEFAULT_START_YEAR)
    p.add_argument("--end-year", type=int, default=DEFAULT_END_YEAR)
    p.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.add_argument("--buffer", type=float, default=0.5, help="degrees added around the ADM0 bounding box (default 0.5)")
    p.add_argument("--overwrite", action="store_true", help="re-download years that already have an output file")
    p.add_argument("--retries", type=int, default=5, help="attempts per file (default 5)")
    p.add_argument("--workers", type=int, default=4,
                   help="parallel downloads (default 4; CEDA serves ~0.3 MB/s per connection, ~2 min per file)")
    args = p.parse_args()
    if not GMID_FIRST_YEAR <= args.start_year <= args.end_year <= GMID_LAST_YEAR:
        sys.exit(f"ERROR: years must lie within {GMID_FIRST_YEAR}-{GMID_LAST_YEAR} and start <= end")
    if args.buffer < 0:
        sys.exit("ERROR: --buffer must be >= 0")
    if args.workers < 1:
        sys.exit("ERROR: --workers must be >= 1")
    return args


def remote_dir(version: str, scale: int) -> str:
    return f"{version}/monthly/spei/scale_{scale:02d}"


def source_name(version: str, scale: int, year: int) -> str:
    return f"{FILE_PREFIX[version]}_mon_spei_{scale:02d}_{year}.nc"


def output_name(version: str, scale: int, year: int) -> str:
    return f"gmid_{version}_mon_spei_{scale:02d}_{year}_AFG.nc"


HEADERS = {"User-Agent": "gmid-spei-download/1.0 (python-requests)"}


def fetch_listing(version: str, scale: int) -> dict[str, dict]:
    """File name -> {size, md5} from the CEDA JSON directory listing."""
    url = f"{LISTING_URL}/{remote_dir(version, scale)}?json"
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return {i["name"]: i for i in r.json()["items"] if i.get("type") == "file"}


def download(url: str, dest: Path, size: int | None, md5: str | None, retries: int) -> None:
    for attempt in range(1, retries + 1):
        try:
            h = hashlib.md5()
            with requests.get(url, headers=HEADERS, stream=True, timeout=(30, 300)) as r:
                r.raise_for_status()
                with open(dest, "wb") as fh:
                    for chunk in r.iter_content(CHUNK):
                        fh.write(chunk)
                        h.update(chunk)
            got = dest.stat().st_size
            if size is not None and got != size:
                raise OSError(f"size {got} != expected {size}")
            if md5 and h.hexdigest() != md5:
                raise OSError(f"MD5 {h.hexdigest()} != expected {md5}")
            return
        except (requests.RequestException, OSError) as e:
            dest.unlink(missing_ok=True)
            if attempt == retries:
                raise RuntimeError(f"download failed after {retries} attempts: {url}: {e}") from e
            wait = 30 * attempt
            print(f"    {dest.name}: attempt {attempt} failed ({e}); retrying in {wait} s", flush=True)
            time.sleep(wait)


def subset_to_file(src: Path, dst: Path, bbox: tuple[float, float, float, float], year: int, attrs: dict) -> None:
    lon_min, lat_min, lon_max, lat_max = bbox
    with xr.open_dataset(src) as ds:
        lat_asc = bool(ds.lat[0] < ds.lat[-1])
        lat_slice = slice(lat_min, lat_max) if lat_asc else slice(lat_max, lat_min)
        sub = ds[["spei"]].sel(lat=lat_slice, lon=slice(lon_min, lon_max)).load()

    n_time = sub.sizes["time"]
    years = set(pd.DatetimeIndex(sub.time.values).year)
    if n_time != 12 or years != {year}:
        raise ValueError(f"{src.name}: expected 12 months of {year}, found {n_time} steps in {sorted(years)}")

    sub["spei"] = sub["spei"].astype(np.float32)
    sub["spei"].attrs.pop("_FillValue", None)
    sub.attrs.update(attrs)
    encoding = {
        "spei": {"dtype": "float32", "zlib": True, "complevel": 4, "_FillValue": np.float32(np.nan)},
        "time": {"units": "days since 1970-01-01", "calendar": "standard"},
    }
    tmp = dst.with_suffix(".nc.part")
    sub.to_netcdf(tmp, encoding=encoding)
    tmp.replace(dst)


def year_stats(path: Path) -> dict:
    with xr.open_dataset(path) as ds:
        v = ds["spei"].values
        times = pd.DatetimeIndex(ds.time.values)
        finite = v[np.isfinite(v)]
        return {
            "file": path.name,
            "source_file": ds.attrs.get("SOURCE_FILE", ""),
            "source_md5": ds.attrs.get("SOURCE_MD5", ""),
            "first_month": f"{times[0]:%Y-%m}",
            "last_month": f"{times[-1]:%Y-%m}",
            "n_months": len(times),
            "n_lat": ds.sizes["lat"],
            "n_lon": ds.sizes["lon"],
            "cells": int(v.size),
            "nan": int(np.isnan(v).sum()),
            "neg_inf": int(np.isneginf(v).sum()),
            "pos_inf": int(np.isposinf(v).sum()),
            "min_finite": round(float(finite.min()), 3) if finite.size else "",
            "max_finite": round(float(finite.max()), 3) if finite.size else "",
            "_months": [(t.year, t.month) for t in times],
            "_grid": (ds.lat.values.copy(), ds.lon.values.copy()),
        }


def check_and_log(out_dir: Path, version: str, scale: int, start: int, end: int) -> None:
    rows = [year_stats(out_dir / output_name(version, scale, y)) for y in range(start, end + 1)]

    months = [m for r in rows for m in r["_months"]]
    expected = [(y, m) for y in range(start, end + 1) for m in range(1, 13)]
    if months != expected:
        missing = sorted(set(expected) - set(months))
        sys.exit(f"ERROR: SPEI-{scale:02d} series is not complete/consecutive; missing e.g. {missing[:5]}")

    lat0, lon0 = rows[0]["_grid"]
    for r in rows[1:]:
        lat, lon = r["_grid"]
        if lat.shape != lat0.shape or lon.shape != lon0.shape or not (np.allclose(lat, lat0) and np.allclose(lon, lon0)):
            sys.exit(f"ERROR: {r['file']} is on a different grid than {rows[0]['file']}")

    fields = [k for k in rows[0] if not k.startswith("_")]
    with open(out_dir / "download_log.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"  Series check OK: {len(months)} consecutive months {start}-01 to {end}-12, "
          f"grid {len(lat0)} x {len(lon0)} (lat x lon), "
          f"lat {lat0.min():.2f}..{lat0.max():.2f}, lon {lon0.min():.2f}..{lon0.max():.2f}")
    print(f"  Cells with -inf: {sum(r['neg_inf'] for r in rows)}, +inf: {sum(r['pos_inf'] for r in rows)}, "
          f"NaN: {sum(r['nan'] for r in rows)} (all months, whole bbox; see download_log.csv)")


def process_year(args: argparse.Namespace, scale: int, year: int, meta: dict, out_dir: Path,
                 bbox: tuple[float, float, float, float]) -> str:
    """Download one global year file, write the Afghanistan subset, delete the global file."""
    name = source_name(args.version, scale, year)
    dst = out_dir / output_name(args.version, scale, year)
    url = f"{DOWNLOAD_URL}/{remote_dir(args.version, scale)}/{name}?download=1"
    tmp = out_dir / f"_global_{name}"
    t0 = time.time()
    try:
        download(url, tmp, meta.get("size"), meta.get("md5"), args.retries)
        subset_to_file(tmp, dst, bbox, year, {
            "SOURCE_DATASET": f"GMID {args.version} monthly SPEI-{scale:02d}, {DOI}",
            "SOURCE_URL": url.removesuffix("?download=1"),
            "SOURCE_FILE": name,
            "SOURCE_MD5": meta.get("md5") or "",
            "SUBSET_BBOX": ", ".join(f"{x:.4f}" for x in bbox) + " (lon_min, lat_min, lon_max, lat_max)",
            "SUBSET_NOTE": "Afghanistan ADM0 bbox + buffer; values unchanged except float64 -> float32",
        })
    finally:
        tmp.unlink(missing_ok=True)
    return f"{name} -> {dst.name} ({meta.get('size', 0) / 1e6:.0f} MB, {time.time() - t0:.0f} s)"


def main() -> None:
    args = parse_args()

    adm0 = gpd.read_file(args.boundary)
    if adm0.crs is not None and adm0.crs.to_epsg() != 4326:
        adm0 = adm0.to_crs(4326)
    b = adm0.total_bounds
    bbox = tuple(float(x) for x in (b[0] - args.buffer, b[1] - args.buffer, b[2] + args.buffer, b[3] + args.buffer))
    print("Subset bbox (lon_min, lat_min, lon_max, lat_max): " + ", ".join(f"{x:.3f}" for x in bbox))

    years = list(range(args.start_year, args.end_year + 1))
    all_failed: dict[int, list[int]] = {}
    for scale in args.scales:
        out_dir = args.output_dir / args.version / f"SPEI-{scale:02d}"
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"\nGMID {args.version} SPEI-{scale:02d}, {years[0]}-{years[-1]} -> {out_dir}")

        listing = fetch_listing(args.version, scale)
        missing_remote = [y for y in years if source_name(args.version, scale, y) not in listing]
        if missing_remote:
            sys.exit(f"ERROR: not on CEDA for SPEI-{scale:02d}: {missing_remote}")

        todo = [y for y in years if args.overwrite or not (out_dir / output_name(args.version, scale, y)).exists()]
        if len(todo) < len(years):
            print(f"  {len(years) - len(todo)} year(s) already downloaded, skipped (use --overwrite to redo)")

        failed = []
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(process_year, args, scale, y, listing[source_name(args.version, scale, y)],
                                   out_dir, bbox): y for y in todo}
            for i, fut in enumerate(as_completed(futures), 1):
                try:
                    print(f"  [{i:2d}/{len(todo)}] {fut.result()}", flush=True)
                except Exception as e:  # keep the other downloads going, report at the end
                    failed.append(futures[fut])
                    print(f"  [{i:2d}/{len(todo)}] FAILED {futures[fut]}: {e}", flush=True)
        if failed:  # carry on with the next scale; the series check needs all years
            all_failed[scale] = sorted(failed)
            print(f"  SPEI-{scale:02d}: {len(failed)} year(s) failed, series check skipped")
            continue

        check_and_log(out_dir, args.version, scale, years[0], years[-1])

    if all_failed:
        sys.exit("\nERROR: failed downloads: "
                 + "; ".join(f"SPEI-{s:02d}: {ys}" for s, ys in all_failed.items())
                 + ". Rerun the same command to retry only these (CEDA errors are usually transient).")
    print("\nDone.")


if __name__ == "__main__":
    main()
