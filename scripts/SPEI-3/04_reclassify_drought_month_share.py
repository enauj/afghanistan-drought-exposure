"""Reclassify GMID drought-month share rasters (output of SPEI-3/02_drought_month_share.py) into four classes.

Classes (S_month in percent, upper bound inclusive, so exact 5 / 10 / 15 % fall into the lower class)
    1   0 - 5 %      0 <= S <= 5
    2   5 - 10 %     5 <  S <= 10
    3   10 - 15 %    10 < S <= 15
    4   > 15 %       S > 15
    0   nodata (outside Afghanistan / no valid month)

S_month is a ratio of whole months, so exact boundary values occur (e.g. 9 / 60 = 15 %). The classes are
therefore computed from the integer count rasters (drought months * 100 vs. bound * valid months), not from the
float32 percent raster, so float rounding cannot push a pixel across a boundary.

Input  (per label, default: SPEI-3_wet_end_12-05_below_-1.5 and SPEI-6_all_months_below_-1.5)
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_count.tif
    data/interim/SPEI-<scale>_indicators/<label>/<label>_valid_month_count.tif
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_percent.tif   (consistency check)

Output
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_class.tif
        uint8, values 1-4, nodata 0, embedded colour table (opens styled in QGIS)

Usage
    python scripts/SPEI-3/04_reclassify_drought_month_share.py
    python scripts/SPEI-3/04_reclassify_drought_month_share.py --labels SPEI-3_all_months_below_-1.5
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import rasterio

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = ("SPEI-3_wet_end_12-05_below_-1.5", "SPEI-6_all_months_below_-1.5")
BOUNDS = (5, 10, 15)  # percent, upper bound of classes 1-3
CLASS_NAMES = {1: "0-5 %", 2: "5-10 %", 3: "10-15 %", 4: "> 15 %"}
NODATA = 0
# Sequential yellow-to-red ramp (ColorBrewer YlOrRd, 4 classes)
COLORS = {1: (255, 255, 178, 255), 2: (254, 204, 92, 255), 3: (253, 141, 60, 255), 4: (227, 26, 28, 255)}


def reclassify(drought: np.ndarray, valid: np.ndarray, valid_mask: np.ndarray) -> np.ndarray:
    d = drought.astype(np.int64) * 100
    v = valid.astype(np.int64)
    cls = np.full(drought.shape, 4, dtype=np.uint8)
    for k, b in reversed(list(enumerate(BOUNDS, start=1))):  # 15 -> 3, 10 -> 2, 5 -> 1
        cls[d <= b * v] = k
    cls[~valid_mask] = NODATA
    return cls


def run(label: str) -> None:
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

    cls = reclassify(drought.filled(0), valid.filled(0), valid_mask)

    out = folder / f"{label}_drought_month_share_class.tif"
    profile.update(dtype="uint8", nodata=NODATA, count=1, compress="deflate", predictor=2)
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(cls, 1)
        dst.write_colormap(1, {NODATA: (0, 0, 0, 0), **COLORS})
        dst.update_tags(
            source=f"{label}_drought_month_share_percent.tif (via drought/valid month counts)",
            classes="; ".join(f"{k}: {n}" for k, n in CLASS_NAMES.items()) + "; 0: nodata",
            boundaries="upper bound inclusive: 1 = [0,5], 2 = (5,10], 3 = (10,15], 4 = (15,100]",
        )

    n = int(valid_mask.sum())
    print(f"{label}  ->  {out.relative_to(ROOT)}")
    for k, name in CLASS_NAMES.items():
        c = int((cls == k).sum())
        print(f"    class {k} ({name:>7}): {c:5d} px  {c / n * 100:5.1f} %")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", nargs="+", default=list(DEFAULT_LABELS), help="indicator labels to reclassify")
    for label in p.parse_args().labels:
        run(label)


if __name__ == "__main__":
    main()
