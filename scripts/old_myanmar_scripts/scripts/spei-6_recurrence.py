from pathlib import Path

import numpy as np
import rasterio


# ============================================================
# User settings
# ============================================================

BASE_DIR = Path(".")

INPUT_DIR = BASE_DIR / "SPEI-6_myanmar_clipped"

# Adjust threshold:
# -1.0 = moderate-or-worse drought
# -1.5 = severe-or-worse drought
SPEI_THRESHOLD = -1.5

# Adjust this label when running different thresholds.
# Example:
# "SPEI-6_below_-1.0"
# "SPEI-6_below_-1.5"
OUTPUT_LABEL = "SPEI-6_below_-1.5"

OUTPUT_DIR = BASE_DIR / "SPEI-6_recurrence_outputs"

# Main outputs
OUTPUT_RECURRENCE_NUMBER = OUTPUT_DIR / f"{OUTPUT_LABEL}_recurrence_number.tif"
OUTPUT_RECURRENCE_RATE = OUTPUT_DIR / f"{OUTPUT_LABEL}_recurrence_rate_percent.tif"

# QA/QC output
OUTPUT_VALID_MONTH_COUNT = OUTPUT_DIR / f"{OUTPUT_LABEL}_valid_month_count.tif"

RASTER_PATTERN = "*.tif"
OUTPUT_NODATA_FLOAT = -9999.0
OUTPUT_NODATA_INT = 65535


# ============================================================
# Helper functions
# ============================================================

def find_rasters(input_dir: Path, pattern: str):
    rasters = sorted(input_dir.rglob(pattern))
    rasters = [p for p in rasters if p.is_file()]

    if not rasters:
        raise FileNotFoundError(
            f"No rasters found in {input_dir.resolve()} with pattern '{pattern}'"
        )

    return rasters


def read_valid_array(src):
    data = src.read(1).astype("float32")
    nodata = src.nodata

    if nodata is None:
        valid = np.isfinite(data)
    else:
        valid = np.isfinite(data) & (data != nodata)

    return data, valid


def check_alignment(src, reference_profile, reference_transform, reference_crs, raster_path):
    if src.width != reference_profile["width"] or src.height != reference_profile["height"]:
        raise ValueError(
            f"Raster dimensions do not match reference raster:\n"
            f"Raster: {raster_path}\n"
            f"Expected: {reference_profile['width']} x {reference_profile['height']}\n"
            f"Found: {src.width} x {src.height}"
        )

    if src.transform != reference_transform:
        raise ValueError(
            f"Raster transform does not match reference raster:\n"
            f"Raster: {raster_path}"
        )

    if src.crs != reference_crs:
        raise ValueError(
            f"Raster CRS does not match reference raster:\n"
            f"Raster: {raster_path}\n"
            f"Expected: {reference_crs}\n"
            f"Found: {src.crs}"
        )


# ============================================================
# Main processing
# ============================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    raster_files = find_rasters(INPUT_DIR, RASTER_PATTERN)
    total_input_months = len(raster_files)

    print(f"Found {total_input_months} monthly SPEI-6 rasters.")
    print(f"Using SPEI threshold: {SPEI_THRESHOLD}")
    print(f"Output label: {OUTPUT_LABEL}")

    reference_raster = raster_files[0]

    with rasterio.open(reference_raster) as ref:
        profile = ref.profile.copy()
        reference_transform = ref.transform
        reference_crs = ref.crs
        height = ref.height
        width = ref.width

    recurrence_number = np.zeros((height, width), dtype=np.uint16)
    valid_month_count = np.zeros((height, width), dtype=np.uint16)

    for i, raster_path in enumerate(raster_files, start=1):
        print(f"[{i}/{total_input_months}] Processing {raster_path}")

        with rasterio.open(raster_path) as src:
            check_alignment(
                src=src,
                reference_profile=profile,
                reference_transform=reference_transform,
                reference_crs=reference_crs,
                raster_path=raster_path
            )

            data, valid = read_valid_array(src)

            drought = valid & (data <= SPEI_THRESHOLD)

            recurrence_number += drought.astype(np.uint16)
            valid_month_count += valid.astype(np.uint16)

    recurrence_rate = np.full((height, width), OUTPUT_NODATA_FLOAT, dtype=np.float32)

    valid_pixels = valid_month_count > 0
    recurrence_rate[valid_pixels] = (
        recurrence_number[valid_pixels].astype(np.float32)
        / valid_month_count[valid_pixels].astype(np.float32)
        * 100.0
    )

    # Mask recurrence number where there are no valid observations
    recurrence_number_out = recurrence_number.copy()
    recurrence_number_out[~valid_pixels] = OUTPUT_NODATA_INT

    # Output profiles
    number_profile = profile.copy()
    number_profile.update({
        "driver": "GTiff",
        "dtype": "uint16",
        "count": 1,
        "nodata": OUTPUT_NODATA_INT,
        "compress": "lzw"
    })

    rate_profile = profile.copy()
    rate_profile.update({
        "driver": "GTiff",
        "dtype": "float32",
        "count": 1,
        "nodata": OUTPUT_NODATA_FLOAT,
        "compress": "lzw"
    })

    valid_count_profile = profile.copy()
    valid_count_profile.update({
        "driver": "GTiff",
        "dtype": "uint16",
        "count": 1,
        "nodata": 0,
        "compress": "lzw"
    })

    with rasterio.open(OUTPUT_RECURRENCE_NUMBER, "w", **number_profile) as dst:
        dst.write(recurrence_number_out, 1)

    with rasterio.open(OUTPUT_RECURRENCE_RATE, "w", **rate_profile) as dst:
        dst.write(recurrence_rate, 1)

    with rasterio.open(OUTPUT_VALID_MONTH_COUNT, "w", **valid_count_profile) as dst:
        dst.write(valid_month_count, 1)

    print("Done.")
    print(f"Total input rasters/months detected: {total_input_months}")
    print(f"Recurrence number raster: {OUTPUT_RECURRENCE_NUMBER}")
    print(f"Recurrence rate raster: {OUTPUT_RECURRENCE_RATE}")
    print(f"Valid month count raster: {OUTPUT_VALID_MONTH_COUNT}")

    if total_input_months != 360:
        print(
            f"Warning: expected 360 months, but found {total_input_months} raster files. "
            "Check whether all months are present."
        )


if __name__ == "__main__":
    main()