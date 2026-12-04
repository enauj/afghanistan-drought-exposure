"""Download the Global Aridity Index v3.1 (annual) and keep an Afghanistan subset.

Source
    Zomer, R.J., Xu, J. & Trabucco, A. (2022). Version 3 of the Global Aridity Index and Potential
    Evapotranspiration Database. Scientific Data 9, 409. https://doi.org/10.1038/s41597-022-01493-1
    Data (v3.1): https://doi.org/10.6084/m9.figshare.7504448  (file Global-AI_ET0__annual_v3_1.zip, 646 MB)

    AI = mean annual precipitation / mean annual reference evapotranspiration (FAO-56 Penman-Monteith),
    1970-2000 climatology (WorldClim 2.1), 30 arc-seconds (~1 km).

Output (data/input/aridity/)
    ai_v31_yr_AFG.tif   Afghanistan bbox + buffer, values as published (see "Scaling" below)

UNEP aridity classes (on the unscaled AI): hyper-arid < 0.03, arid 0.03-0.2, semi-arid 0.2-0.5,
dry sub-humid 0.5-0.65, humid > 0.65. Zomer et al. use 0.03 as the hyper-arid limit (UNEP 1997: 0.05).

Scaling
    The published integers are AI x 10,000. The script checks this from the Afghanistan values and
    writes the scale into the tags (AI_SCALE_FACTOR); divide by it before applying the classes.

Usage
    python scripts/00b_download_aridity_index.py
    python scripts/00b_download_aridity_index.py --overwrite
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import requests
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BOUNDARY = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "input" / "aridity"

FIGSHARE_ARTICLE = "https://api.figshare.com/v2/articles/7504448"
ZIP_NAME = "Global-AI_ET0__annual_v3_1.zip"
MEMBER = "Global-AI_ET0__annual_v3_1/ai_v31_yr.tif"
OUTPUT_NAME = "ai_v31_yr_AFG.tif"
DOI = "https://doi.org/10.6084/m9.figshare.7504448"
HEADERS = {"User-Agent": "aridity-index-download/1.0 (python-requests)"}
CHUNK = 1 << 22  # 4 MiB


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--boundary", type=Path, default=DEFAULT_BOUNDARY)
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.add_argument("--buffer", type=float, default=0.5, help="degrees added around the ADM0 bounding box (default 0.5)")
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()


def figshare_file() -> dict:
    r = requests.get(FIGSHARE_ARTICLE, headers=HEADERS, timeout=60)
    r.raise_for_status()
    files = {f["name"]: f for f in r.json()["files"]}
    if ZIP_NAME not in files:
        sys.exit(f"ERROR: {ZIP_NAME} not in the figshare record; files: {sorted(files)}")
    return files[ZIP_NAME]


def download(url: str, dest: Path, size: int, md5: str) -> None:
    h = hashlib.md5()
    done = 0
    with requests.get(url, headers=HEADERS, stream=True, timeout=(30, 300)) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(CHUNK):
                fh.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if done % (100 * CHUNK) < CHUNK:
                    print(f"  {done / 1e6:.0f} / {size / 1e6:.0f} MB", flush=True)
    if dest.stat().st_size != size:
        raise OSError(f"size {dest.stat().st_size} != expected {size}")
    if md5 and h.hexdigest() != md5:
        raise OSError(f"MD5 {h.hexdigest()} != expected {md5}")


def main() -> None:
    args = parse_args()
    out = args.output_dir / OUTPUT_NAME
    if out.exists() and not args.overwrite:
        sys.exit(f"{out} exists (use --overwrite to redo)")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    adm0 = gpd.read_file(args.boundary)
    if adm0.crs is not None and adm0.crs.to_epsg() != 4326:
        adm0 = adm0.to_crs(4326)
    b = adm0.total_bounds
    bbox = (b[0] - args.buffer, b[1] - args.buffer, b[2] + args.buffer, b[3] + args.buffer)

    meta = figshare_file()
    tmp_zip = args.output_dir / f"_{ZIP_NAME}"
    tmp_tif = args.output_dir / "_ai_v31_yr_global.tif"
    try:
        print(f"Downloading {ZIP_NAME} ({meta['size'] / 1e6:.0f} MB)")
        download(meta["download_url"], tmp_zip, meta["size"], meta.get("computed_md5") or meta.get("supplied_md5"))
        print(f"Extracting {MEMBER}")
        with zipfile.ZipFile(tmp_zip) as z, z.open(MEMBER) as src, open(tmp_tif, "wb") as dst:
            while chunk := src.read(CHUNK):
                dst.write(chunk)
        tmp_zip.unlink()

        with rasterio.open(tmp_tif) as src:
            if src.crs is None or src.crs.to_epsg() != 4326:
                sys.exit(f"ERROR: unexpected CRS {src.crs}")
            win = from_bounds(*bbox, transform=src.transform).round_offsets().round_lengths()
            data = src.read(1, window=win)
            profile = src.profile.copy()
            profile.update(width=data.shape[1], height=data.shape[0], transform=src.window_transform(win),
                           compress="deflate", tiled=True, blockxsize=256, blockysize=256, driver="GTiff")
            nodata = src.nodata

        valid = data[data != nodata] if nodata is not None else data.ravel()
        median = float(np.median(valid))
        # Afghanistan is arid to semi-arid (AI ~0.05-0.5); a median above 10 means the values are scaled x 10,000
        scale = 10000 if median > 10 else 1
        print(f"Subset {data.shape[1]} x {data.shape[0]} px, dtype {data.dtype}, nodata {nodata}, "
              f"median {median:g} -> scale factor {scale}")

        with rasterio.open(out, "w", **profile) as dst:
            dst.write(data, 1)
            dst.update_tags(
                SOURCE_DATASET=f"Global Aridity Index and ET0 Database v3.1 (Zomer et al. 2022), {DOI}",
                SOURCE_FILE=f"{ZIP_NAME}/{MEMBER}",
                SOURCE_MD5_ZIP=meta.get("computed_md5") or "",
                AI_SCALE_FACTOR=str(scale),
                SUBSET_BBOX=", ".join(f"{x:.4f}" for x in bbox) + " (lon_min, lat_min, lon_max, lat_max)",
            )
        print(f"Written {out}")
    finally:
        tmp_zip.unlink(missing_ok=True)
        tmp_tif.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
