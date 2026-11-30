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

# Drought event definition:
# A drought month is SPEI-6 <= SPEI_THRESHOLD.
# A drought event is at least MIN_CONSECUTIVE_MONTHS drought months in a row.
SPEI_THRESHOLD = -1.5
MIN_CONSECUTIVE_MONTHS = 3

# Adjust this label when running different settings.
# Example:
# "SPEI-6_below_-1.0_min_3_months"
# "SPEI-6_below_-1.5_min_3_months"
OUTPUT_LABEL = "SPEI-6_below_-1.5_min_3_months"

OUTPUT_DIR = BASE_DIR / "SPEI-6_event_outputs"

OUTPUT_EVENT_COUNT = OUTPUT_DIR / f"{OUTPUT_LABEL}_event_count.tif"
OUTPUT_EVENT_MONTH_COUNT = OUTPUT_DIR / f"{OUTPUT_LABEL}_event_month_count.tif"
OUTPUT_MAX_EVENT_DURATION = OUTPUT_DIR / f"{OUTPUT_LABEL}_max_event_duration_months.tif"

RASTER_PATTERN = "*.tif"

# For uint16 outputs, 65535 is used as nodata.
# This is safe because event counts/month counts will be much lower than 65535.
OUTPUT_NODATA = 65535


# ============================================================
# Helper functions
# ============================================================

def extract_date_from_filename(path: Path) -> datetime:
    """
    Extracts date from filenames such as:
    spe06_m_gdo_19960201_m_100_z01_MMR_clipped.tif

    It finds the first 8-digit sequence and parses it as YYYYMMDD.
    """
    match = re.search(r"(\d{8})", path.name)

    if not match:
        raise ValueError(f"Could not find YYYYMMDD date in filename: {path.name}")

    date_str = match.group(1)

    try:
        return datetime.strptime(date_str, "%Y%m%d")
    except ValueError:
        raise ValueError(f"Invalid YYYYMMDD date in filename: {path.name}")


def find_rasters_with_dates(input_dir: Path, pattern: str):
    """
    Recursively finds rasters and extracts dates from filenames.
    Returns a list of tuples: (date, path), sorted by date.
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

    # Check for duplicate dates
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
    Returns the number of calendar months between two dates.
    Example:
    Jan 1996 to Feb 1996 = 1
    Dec 1996 to Jan 1997 = 1
    """
    return (date2.year - date1.year) * 12 + (date2.month - date1.month)


def check_monthly_continuity(dated_rasters):
    """
    Checks whether rasters are monthly and continuous.
    Prints warnings if months are missing or irregular.
    """
    warnings = []

    for i in range(1, len(dated_rasters)):
        previous_date = dated_rasters[i - 1][0]
        current_date = dated_rasters[i][0]

        diff = month_difference(previous_date, current_date)

        if diff != 1:
            warnings.append((previous_date, current_date, diff))

    if warnings:
        print("WARNING: Monthly sequence is not continuous.")
        print("The following date gaps were found:")

        for previous_date, current_date, diff in warnings:
            print(
                f" - {previous_date.strftime('%Y-%m-%d')} to "
                f"{current_date.strftime('%Y-%m-%d')} = {diff} month step"
            )

        print(
            "These gaps will break drought event sequences because only available "
            "rasters are processed."
        )
    else:
        print("Monthly continuity check passed: no missing monthly steps detected.")


def check_alignment(src, reference_profile, reference_transform, reference_crs, raster_path):
    """
    Ensures all rasters align spatially.
    """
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


def read_valid_array(src):
    """
    Reads band 1 and returns:
    - data as float32
    - valid mask where values are finite and not nodata
    """
    data = src.read(1).astype("float32")
    nodata = src.nodata

    if nodata is None:
        valid = np.isfinite(data)
    else:
        valid = np.isfinite(data) & (data != nodata)

    return data, valid


def count_drought_events(drought_stack, valid_stack, min_length):
    """
    Counts drought events per pixel.

    Parameters
    ----------
    drought_stack : bool array
        Shape: time, height, width.
        True where SPEI <= threshold.
    valid_stack : bool array
        Shape: time, height, width.
        True where the SPEI value is valid.
    min_length : int
        Minimum number of consecutive drought months for an event.

    Returns
    -------
    event_count : uint16 array
        Number of qualifying drought events per pixel.
    event_month_count : uint16 array
        Total number of months belonging to qualifying drought events.
    max_event_duration : uint16 array
        Maximum qualifying event duration per pixel.
    valid_any : bool array
        True where the pixel has at least one valid observation.
    """
    n_time, height, width = drought_stack.shape

    event_count = np.zeros((height, width), dtype=np.uint16)
    event_month_count = np.zeros((height, width), dtype=np.uint16)
    max_event_duration = np.zeros((height, width), dtype=np.uint16)

    current_run = np.zeros((height, width), dtype=np.uint16)

    # Tracks pixels that have at least one valid observation
    valid_any = np.any(valid_stack, axis=0)

    for t in range(n_time):
        drought_t = drought_stack[t]
        valid_t = valid_stack[t]

        # Continue run where current month is valid and drought
        current_run[drought_t & valid_t] += 1

        # End run where current month is valid and not drought
        # Missing/nodata months also break the sequence
        run_break = (~drought_t) | (~valid_t)

        ended_run = run_break & (current_run > 0)

        qualifying_event = ended_run & (current_run >= min_length)

        event_count[qualifying_event] += 1
        event_month_count[qualifying_event] += current_run[qualifying_event]
        max_event_duration[qualifying_event] = np.maximum(
            max_event_duration[qualifying_event],
            current_run[qualifying_event]
        )

        # Reset runs where sequence broke
        current_run[run_break] = 0

    # Handle events that continue until the final raster
    qualifying_event_at_end = current_run >= min_length

    event_count[qualifying_event_at_end] += 1
    event_month_count[qualifying_event_at_end] += current_run[qualifying_event_at_end]
    max_event_duration[qualifying_event_at_end] = np.maximum(
        max_event_duration[qualifying_event_at_end],
        current_run[qualifying_event_at_end]
    )

    return event_count, event_month_count, max_event_duration, valid_any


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
    print(f"Minimum consecutive months: {MIN_CONSECUTIVE_MONTHS}")
    print(f"Output label: {OUTPUT_LABEL}")

    check_monthly_continuity(dated_rasters)

    # Use first raster as spatial reference
    reference_raster = dated_rasters[0][1]

    with rasterio.open(reference_raster) as ref:
        profile = ref.profile.copy()
        reference_transform = ref.transform
        reference_crs = ref.crs
        height = ref.height
        width = ref.width

    drought_stack = np.zeros((len(dated_rasters), height, width), dtype=bool)
    valid_stack = np.zeros((len(dated_rasters), height, width), dtype=bool)

    for i, (date, raster_path) in enumerate(dated_rasters):
        print(f"[{i + 1}/{len(dated_rasters)}] Reading {date.strftime('%Y-%m-%d')} - {raster_path.name}")

        with rasterio.open(raster_path) as src:
            check_alignment(
                src=src,
                reference_profile=profile,
                reference_transform=reference_transform,
                reference_crs=reference_crs,
                raster_path=raster_path
            )

            data, valid = read_valid_array(src)

            valid_stack[i] = valid
            drought_stack[i] = valid & (data <= SPEI_THRESHOLD)

    event_count, event_month_count, max_event_duration, valid_any = count_drought_events(
        drought_stack=drought_stack,
        valid_stack=valid_stack,
        min_length=MIN_CONSECUTIVE_MONTHS
    )

    # Apply nodata to pixels with no valid observations
    event_count_out = event_count.copy()
    event_month_count_out = event_month_count.copy()
    max_event_duration_out = max_event_duration.copy()

    event_count_out[~valid_any] = OUTPUT_NODATA
    event_month_count_out[~valid_any] = OUTPUT_NODATA
    max_event_duration_out[~valid_any] = OUTPUT_NODATA

    output_profile = profile.copy()
    output_profile.update({
        "driver": "GTiff",
        "dtype": "uint16",
        "count": 1,
        "nodata": OUTPUT_NODATA,
        "compress": "lzw"
    })

    with rasterio.open(OUTPUT_EVENT_COUNT, "w", **output_profile) as dst:
        dst.write(event_count_out, 1)

    with rasterio.open(OUTPUT_EVENT_MONTH_COUNT, "w", **output_profile) as dst:
        dst.write(event_month_count_out, 1)

    with rasterio.open(OUTPUT_MAX_EVENT_DURATION, "w", **output_profile) as dst:
        dst.write(max_event_duration_out, 1)

    print("Done.")
    print(f"Event count raster: {OUTPUT_EVENT_COUNT}")
    print(f"Event month count raster: {OUTPUT_EVENT_MONTH_COUNT}")
    print(f"Max event duration raster: {OUTPUT_MAX_EVENT_DURATION}")


if __name__ == "__main__":
    main()