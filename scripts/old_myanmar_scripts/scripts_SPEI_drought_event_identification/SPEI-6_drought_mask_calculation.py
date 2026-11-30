from pathlib import Path
import re
from datetime import datetime

import numpy as np
import rasterio


# ============================================================
# User settings
# ============================================================

BASE_DIR = Path(".")

INPUT_DIR = BASE_DIR / "SPEI-6_myanmar_clipped"

# Drought threshold
# -1.0 = moderate-or-worse drought
# -1.5 = severe-or-worse drought
SPEI_THRESHOLD = -1.0

# Output label for easy reruns
OUTPUT_LABEL = "SPEI-6_below_-1.0"

OUTPUT_DIR = BASE_DIR / "SPEI-6_drought_masks" / OUTPUT_LABEL

RASTER_PATTERN = "*.tif"

# Output values
DROUGHT_VALUE = 1
NON_DROUGHT_VALUE = 0
NODATA_VALUE = 255


# ============================================================
# Helper functions
# ============================================================

def extract_date_from_filename(path: Path) -> datetime:
    """
    Extracts YYYYMMDD date from filenames such as:
    spe06_m_gdo_19960201_m_100_z01_MMR_clipped.tif
    """
    match = re.search(r"(\d{8})", path.name)

    if not match:
        raise ValueError(f"Could not find YYYYMMDD date in filename: {path.name}")

    return datetime.strptime(match.group(1), "%Y%m%d")


def find_rasters_with_dates(input_dir: Path, pattern: str):
    """
    Recursively finds rasters and extracts dates from filenames.
    Returns list of tuples: (date, path), sorted by date.
    """
    raster_paths = sorted([p for p in input_dir.rglob(pattern) if p.is_file()])

    if not raster_paths:
        raise FileNotFoundError(
            f"No rasters found in {input_dir.resolve()} with pattern '{pattern}'"
        )

    dated_rasters = []

    for path in raster_paths:
        date = extract_date_from_filename(path)
        dated_rasters.append((date, path))

    dated_rasters = sorted(dated_rasters, key=lambda x: x[0])

    # Check duplicate dates
    seen_dates = {}
    for date, path in dated_rasters:
        if date in seen_dates:
            raise ValueError(
                f"Duplicate raster date found: {date.date()}\n"
                f"First: {seen_dates[date]}\n"
                f"Second: {path}"
            )
        seen_dates[date] = path

    return dated_rasters


def month_difference(date1: datetime, date2: datetime) -> int:
    """
    Calendar month difference.
    Dec 1996 to Jan 1997 = 1.
    """
    return (date2.year - date1.year) * 12 + (date2.month - date1.month)


def check_monthly_continuity(dated_rasters):
    """
    Warns about missing or irregular monthly steps.
    """
    gaps = []

    for i in range(1, len(dated_rasters)):
        previous_date = dated_rasters[i - 1][0]
        current_date = dated_rasters[i][0]
        diff = month_difference(previous_date, current_date)

        if diff != 1:
            gaps.append((previous_date, current_date, diff))

    if gaps:
        print("WARNING: Monthly sequence is not continuous.")
        for previous_date, current_date, diff in gaps:
            print(
                f" - {previous_date.strftime('%Y-%m-%d')} to "
                f"{current_date.strftime('%Y-%m-%d')} = {diff} month step"
            )
    else:
        print("Monthly continuity check passed.")


def read_spei_and_valid_mask(src):
    """
    Reads SPEI band and creates valid-data mask.
    """
    data = src.read(1).astype("float32")
    nodata = src.nodata

    if nodata is None:
        valid = np.isfinite(data)
    else:
        valid = np.isfinite(data) & (data != nodata)

    return data, valid


# ============================================================
# Main processing
# ============================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    dated_rasters = find_rasters_with_dates(INPUT_DIR, RASTER_PATTERN)

    print(f"Found {len(dated_rasters)} monthly SPEI-6 rasters.")
    print(f"First date: {dated_rasters[0][0].strftime('%Y-%m-%d')}")
    print(f"Last date:  {dated_rasters[-1][0].strftime('%Y-%m-%d')}")
    print(f"SPEI threshold: {SPEI_THRESHOLD}")
    print(f"Output folder: {OUTPUT_DIR}")

    check_monthly_continuity(dated_rasters)

    for i, (date, raster_path) in enumerate(dated_rasters, start=1):
        print(f"[{i}/{len(dated_rasters)}] Creating mask for {date.strftime('%Y-%m')}")

        with rasterio.open(raster_path) as src:
            data, valid = read_spei_and_valid_mask(src)

            drought = valid & (data <= SPEI_THRESHOLD)

            mask_array = np.full(data.shape, NODATA_VALUE, dtype=np.uint8)
            mask_array[valid] = NON_DROUGHT_VALUE
            mask_array[drought] = DROUGHT_VALUE

            out_profile = src.profile.copy()
            out_profile.update({
                "driver": "GTiff",
                "dtype": "uint8",
                "count": 1,
                "nodata": NODATA_VALUE,
                "compress": "lzw"
            })

            out_name = f"drought_mask_{OUTPUT_LABEL}_{date.strftime('%Y%m%d')}.tif"
            out_path = OUTPUT_DIR / out_name

            with rasterio.open(out_path, "w", **out_profile) as dst:
                dst.write(mask_array, 1)

    print("Done.")
    print(f"Drought masks saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()