from pathlib import Path
import re
from datetime import datetime

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape


# ============================================================
# User settings
# ============================================================

BASE_DIR = Path(".")

INPUT_DIR = BASE_DIR / "SPEI-6_myanmar_clipped"
ADM2_PATH = BASE_DIR / "admin_boundaries" / "mmr_admin2.shp"

OUTPUT_DIR = BASE_DIR / "SPEI-6_event_tables"

# Drought definition
SPEI_THRESHOLD = -1.0
MIN_CONSECUTIVE_MONTHS = 3

# A month is considered an active national drought month only if at least
# this percentage of valid Myanmar pixels are in drought.
# This prevents tiny isolated pixels from creating national drought events.
MIN_ACTIVE_AREA_PERCENT = 1.0

# Output label
OUTPUT_LABEL = "SPEI-6_below_-1.0_min_3_months"

OUTPUT_CSV = OUTPUT_DIR / f"{OUTPUT_LABEL}_event_table.csv"

# Raster search pattern
RASTER_PATTERN = "*.tif"

# ADM2 field names.
# Adjust these if your shapefile uses different names.
ADM2_NAME_FIELD = "ADM2_EN"
ADM2_PCODE_FIELD = "ADM2_PCODE"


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
    seen = {}
    for date, path in dated_rasters:
        if date in seen:
            raise ValueError(
                f"Duplicate raster date found: {date.date()}\n"
                f"First: {seen[date]}\n"
                f"Second: {path}"
            )
        seen[date] = path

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
        print("Event sequences will be broken at missing months.")
    else:
        print("Monthly continuity check passed.")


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
    Reads band 1 as float32 and creates a valid-data mask.
    """
    data = src.read(1).astype("float32")
    nodata = src.nodata

    if nodata is None:
        valid = np.isfinite(data)
    else:
        valid = np.isfinite(data) & (data != nodata)

    return data, valid


def identify_event_periods(dates, active_months, min_length):
    """
    Identifies consecutive active-month runs with length >= min_length.

    Returns list of dictionaries:
    {
        event_id,
        start_index,
        end_index,
        start_date,
        end_date,
        duration_months
    }
    """
    events = []
    run_start = None
    event_id = 1

    for i, is_active in enumerate(active_months):
        if is_active and run_start is None:
            run_start = i

        if (not is_active or i == len(active_months) - 1) and run_start is not None:
            # If the final month is active, the run ends at i.
            # Otherwise, the run ended at i - 1.
            run_end = i if is_active and i == len(active_months) - 1 else i - 1
            run_length = run_end - run_start + 1

            if run_length >= min_length:
                events.append({
                    "event_id": event_id,
                    "start_index": run_start,
                    "end_index": run_end,
                    "start_date": dates[run_start],
                    "end_date": dates[run_end],
                    "duration_months": run_length
                })
                event_id += 1

            run_start = None

    return events


def polygonize_event_footprint(event_footprint, transform, crs):
    """
    Polygonizes a boolean event footprint raster.

    event_footprint:
        True where pixel was drought at least once during the event.

    Returns GeoDataFrame with dissolved event footprint geometry.
    """
    mask_uint8 = event_footprint.astype("uint8")

    polygons = []

    for geom, value in shapes(mask_uint8, mask=event_footprint, transform=transform):
        if value == 1:
            polygons.append(shape(geom))

    if not polygons:
        return gpd.GeoDataFrame(geometry=[], crs=crs)

    gdf = gpd.GeoDataFrame(geometry=polygons, crs=crs)

    # Dissolve to one multipart event footprint
    gdf["dissolve_id"] = 1
    gdf = gdf.dissolve(by="dissolve_id").reset_index(drop=True)

    return gdf


def get_adm2_fields(adm2):
    """
    Checks ADM2 field availability and falls back if needed.
    """
    name_field = ADM2_NAME_FIELD
    pcode_field = ADM2_PCODE_FIELD

    if name_field not in adm2.columns:
        print(
            f"WARNING: ADM2 name field '{name_field}' not found. "
            "Using first non-geometry column as name field."
        )
        non_geom_cols = [c for c in adm2.columns if c != adm2.geometry.name]
        if not non_geom_cols:
            raise ValueError("No non-geometry columns found in ADM2 file.")
        name_field = non_geom_cols[0]

    if pcode_field not in adm2.columns:
        print(
            f"WARNING: ADM2 pcode field '{pcode_field}' not found. "
            "Using ADM2 index as pcode."
        )
        adm2["_ADM2_INDEX_ID"] = adm2.index.astype(str)
        pcode_field = "_ADM2_INDEX_ID"

    return adm2, name_field, pcode_field


# ============================================================
# Main processing
# ============================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not ADM2_PATH.exists():
        raise FileNotFoundError(f"ADM2 shapefile not found: {ADM2_PATH}")

    dated_rasters = find_rasters_with_dates(INPUT_DIR, RASTER_PATTERN)
    dates = [d for d, _ in dated_rasters]

    print(f"Found {len(dated_rasters)} monthly SPEI-6 rasters.")
    print(f"First date: {dates[0].strftime('%Y-%m-%d')}")
    print(f"Last date:  {dates[-1].strftime('%Y-%m-%d')}")
    print(f"SPEI threshold: {SPEI_THRESHOLD}")
    print(f"Minimum consecutive months: {MIN_CONSECUTIVE_MONTHS}")
    print(f"Minimum active area percent: {MIN_ACTIVE_AREA_PERCENT}")

    check_monthly_continuity(dated_rasters)

    # Use first raster as spatial reference
    reference_raster = dated_rasters[0][1]

    with rasterio.open(reference_raster) as ref:
        profile = ref.profile.copy()
        reference_transform = ref.transform
        reference_crs = ref.crs
        height = ref.height
        width = ref.width

    # Load ADM2 and reproject to raster CRS
    adm2 = gpd.read_file(ADM2_PATH)

    if adm2.empty:
        raise ValueError("ADM2 shapefile is empty.")

    adm2 = adm2.to_crs(reference_crs)
    adm2, adm2_name_field, adm2_pcode_field = get_adm2_fields(adm2)

    # Store monthly drought and valid masks
    drought_stack = np.zeros((len(dated_rasters), height, width), dtype=bool)
    valid_stack = np.zeros((len(dated_rasters), height, width), dtype=bool)

    active_months = []
    active_area_percentages = []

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
            drought = valid & (data <= SPEI_THRESHOLD)

            drought_stack[i] = drought
            valid_stack[i] = valid

            valid_pixel_count = int(valid.sum())
            drought_pixel_count = int(drought.sum())

            if valid_pixel_count == 0:
                active_area_percent = 0.0
            else:
                active_area_percent = drought_pixel_count / valid_pixel_count * 100.0

            is_active = active_area_percent >= MIN_ACTIVE_AREA_PERCENT

            active_months.append(is_active)
            active_area_percentages.append(active_area_percent)

    active_months = np.array(active_months, dtype=bool)
    active_area_percentages = np.array(active_area_percentages, dtype=np.float32)

    events = identify_event_periods(
        dates=dates,
        active_months=active_months,
        min_length=MIN_CONSECUTIVE_MONTHS
    )

    print(f"Identified {len(events)} drought event(s).")

    rows = []

    for event in events:
        event_id = event["event_id"]
        start_i = event["start_index"]
        end_i = event["end_index"]

        print(
            f"Summarizing event {event_id}: "
            f"{event['start_date'].strftime('%Y-%m')} to "
            f"{event['end_date'].strftime('%Y-%m')}"
        )

        event_drought_stack = drought_stack[start_i:end_i + 1]
        event_valid_stack = valid_stack[start_i:end_i + 1]

        # Event footprint: pixels drought at least once during the event
        event_footprint = np.any(event_drought_stack, axis=0)

        # SPEI stats over drought pixels during event
        spei_values = []

        for t in range(start_i, end_i + 1):
            raster_path = dated_rasters[t][1]

            with rasterio.open(raster_path) as src:
                data, valid = read_valid_array(src)
                drought = valid & (data <= SPEI_THRESHOLD)
                values = data[drought]

                if values.size > 0:
                    spei_values.append(values)

        if spei_values:
            spei_values = np.concatenate(spei_values)
            mean_spei = float(np.mean(spei_values))
            min_spei = float(np.min(spei_values))
            max_spei = float(np.max(spei_values))
        else:
            mean_spei = np.nan
            min_spei = np.nan
            max_spei = np.nan

        # Max pixel duration within this event
        max_pixel_duration = 0
        current_run = np.zeros((height, width), dtype=np.uint16)

        for local_t in range(event_drought_stack.shape[0]):
            drought_t = event_drought_stack[local_t]
            valid_t = event_valid_stack[local_t]

            current_run[drought_t & valid_t] += 1
            current_run[(~drought_t) | (~valid_t)] = 0

            this_max = int(current_run.max())
            if this_max > max_pixel_duration:
                max_pixel_duration = this_max

        # Polygonize event footprint and spatial join with ADM2
        footprint_gdf = polygonize_event_footprint(
            event_footprint=event_footprint,
            transform=reference_transform,
            crs=reference_crs
        )

        if footprint_gdf.empty:
            adm2_names = []
            adm2_pcodes = []
        else:
            joined = gpd.sjoin(
                adm2,
                footprint_gdf,
                how="inner",
                predicate="intersects"
            )

            adm2_names = sorted(joined[adm2_name_field].dropna().astype(str).unique().tolist())
            adm2_pcodes = sorted(joined[adm2_pcode_field].dropna().astype(str).unique().tolist())

        event_active_area_mean = float(np.mean(active_area_percentages[start_i:end_i + 1]))
        event_active_area_max = float(np.max(active_area_percentages[start_i:end_i + 1]))

        rows.append({
            "event_id": event_id,
            "start_date": event["start_date"].strftime("%Y-%m-%d"),
            "end_date": event["end_date"].strftime("%Y-%m-%d"),
            "duration_months": event["duration_months"],
            "max_pixel_duration_months": max_pixel_duration,
            "spei_threshold": SPEI_THRESHOLD,
            "min_consecutive_months": MIN_CONSECUTIVE_MONTHS,
            "min_active_area_percent": MIN_ACTIVE_AREA_PERCENT,
            "mean_spei_drought_pixels": mean_spei,
            "min_spei_drought_pixels": min_spei,
            "max_spei_drought_pixels": max_spei,
            "mean_active_area_percent": event_active_area_mean,
            "max_active_area_percent": event_active_area_max,
            "adm2_count_any_overlap": len(adm2_pcodes),
            "adm2_pcodes_any_overlap": "; ".join(adm2_pcodes),
            "adm2_names_any_overlap": "; ".join(adm2_names)
        })

    event_table = pd.DataFrame(rows)

    event_table.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    print("Done.")
    print(f"Event table saved to: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()