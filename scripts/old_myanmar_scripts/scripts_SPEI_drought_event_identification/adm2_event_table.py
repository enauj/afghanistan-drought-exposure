from pathlib import Path
import re
from datetime import datetime

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import rasterize


# ============================================================
# User settings
# ============================================================

BASE_DIR = Path(".")

# Monthly drought masks created by Script A
MASK_DIR = BASE_DIR / "SPEI-6_drought_masks" / "SPEI-6_below_-1.0"

# Original clipped SPEI rasters, used to calculate SPEI stats for events
SPEI_DIR = BASE_DIR / "SPEI-6_myanmar_clipped"

# ADM2 boundary
ADM2_PATH = BASE_DIR / "admin_boundaries" / "mmr_admin2.shp"

OUTPUT_DIR = BASE_DIR / "SPEI-6_event_tables"

# Event definition
DROUGHT_PIXEL_VALUE = 1
MASK_NODATA_VALUE = 255

ADM2_AREA_THRESHOLD_PERCENT = 10.0
MIN_CONSECUTIVE_MONTHS = 3

# Same threshold used to create the masks
SPEI_THRESHOLD = -1.0

OUTPUT_LABEL = "ADM2_SPEI-6_below_-1.0_min_3_months_area_10pct"

OUTPUT_CSV = OUTPUT_DIR / f"{OUTPUT_LABEL}_event_table.csv"

# File patterns
MASK_PATTERN = "*.tif"
SPEI_PATTERN = "*.tif"

# ADM2 field names.
# Adjust if your shapefile uses different names.
ADM2_NAME_FIELD = "ADM2_EN"
ADM2_PCODE_FIELD = "ADM2_PCODE"


# ============================================================
# Helper functions
# ============================================================

def extract_date_from_filename(path: Path) -> datetime:
    """
    Extracts YYYYMMDD date from filenames.
    Works for:
    drought_mask_SPEI-6_below_-1.0_19960201.tif
    spe06_m_gdo_19960201_m_100_z01_MMR_clipped.tif
    """
    matches = re.findall(r"(\d{8})", path.name)

    if not matches:
        raise ValueError(f"Could not find YYYYMMDD date in filename: {path.name}")

    # Use the last 8-digit date, safest for generated mask names
    date_str = matches[-1]

    return datetime.strptime(date_str, "%Y%m%d")


def find_rasters_with_dates(input_dir: Path, pattern: str):
    rasters = sorted([p for p in input_dir.rglob(pattern) if p.is_file()])

    if not rasters:
        raise FileNotFoundError(
            f"No rasters found in {input_dir.resolve()} with pattern '{pattern}'"
        )

    dated = []
    for path in rasters:
        date = extract_date_from_filename(path)
        dated.append((date, path))

    dated = sorted(dated, key=lambda x: x[0])

    seen = {}
    for date, path in dated:
        if date in seen:
            raise ValueError(
                f"Duplicate raster date found: {date.date()}\n"
                f"First: {seen[date]}\n"
                f"Second: {path}"
            )
        seen[date] = path

    return dated


def month_difference(date1: datetime, date2: datetime) -> int:
    return (date2.year - date1.year) * 12 + (date2.month - date1.month)


def check_monthly_continuity(dated_rasters):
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
        print("ADM2 event sequences will be broken at missing months.")
    else:
        print("Monthly continuity check passed.")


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


def get_adm2_fields(adm2):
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


def rasterize_adm2(adm2, pcode_field, out_shape, transform):
    """
    Rasterizes ADM2 polygons to the drought-mask grid.

    Each ADM2 receives a numeric integer ID.
    A lookup table links numeric ID back to ADM2 name/pcode.
    """
    adm2 = adm2.copy()
    adm2["_adm2_numeric_id"] = np.arange(1, len(adm2) + 1, dtype=np.int32)

    shapes = [
        (geom, int(adm2_id))
        for geom, adm2_id in zip(adm2.geometry, adm2["_adm2_numeric_id"])
        if geom is not None and not geom.is_empty
    ]

    adm2_raster = rasterize(
        shapes=shapes,
        out_shape=out_shape,
        transform=transform,
        fill=0,
        dtype="int32",
        all_touched=False
    )

    lookup = adm2[["_adm2_numeric_id", pcode_field, ADM2_NAME_FIELD if ADM2_NAME_FIELD in adm2.columns else pcode_field]].copy()

    return adm2_raster, adm2


def read_spei_valid(src):
    data = src.read(1).astype("float32")
    nodata = src.nodata

    if nodata is None:
        valid = np.isfinite(data)
    else:
        valid = np.isfinite(data) & (data != nodata)

    return data, valid


def identify_runs_for_adm2(dates, is_drought_series, min_length):
    """
    Returns drought-event runs for one ADM2.
    """
    events = []
    run_start = None

    for i, active in enumerate(is_drought_series):
        if active and run_start is None:
            run_start = i

        if (not active or i == len(is_drought_series) - 1) and run_start is not None:
            run_end = i if active and i == len(is_drought_series) - 1 else i - 1
            run_length = run_end - run_start + 1

            if run_length >= min_length:
                events.append({
                    "start_index": run_start,
                    "end_index": run_end,
                    "start_date": dates[run_start],
                    "end_date": dates[run_end],
                    "duration_months": run_length
                })

            run_start = None

    return events


# ============================================================
# Main processing
# ============================================================

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    mask_rasters = find_rasters_with_dates(MASK_DIR, MASK_PATTERN)
    spei_rasters = find_rasters_with_dates(SPEI_DIR, SPEI_PATTERN)

    mask_dates = [d for d, _ in mask_rasters]
    spei_by_date = {d: p for d, p in spei_rasters}

    missing_spei_dates = [d for d in mask_dates if d not in spei_by_date]
    if missing_spei_dates:
        raise ValueError(
            "Some mask dates do not have matching SPEI rasters:\n"
            + "\n".join([d.strftime("%Y-%m-%d") for d in missing_spei_dates[:20]])
        )

    print(f"Found {len(mask_rasters)} monthly drought-mask rasters.")
    print(f"First date: {mask_dates[0].strftime('%Y-%m-%d')}")
    print(f"Last date:  {mask_dates[-1].strftime('%Y-%m-%d')}")
    print(f"ADM2 area threshold: {ADM2_AREA_THRESHOLD_PERCENT}%")
    print(f"Minimum consecutive months: {MIN_CONSECUTIVE_MONTHS}")

    check_monthly_continuity(mask_rasters)

    # Reference raster
    reference_raster = mask_rasters[0][1]

    with rasterio.open(reference_raster) as ref:
        reference_profile = ref.profile.copy()
        reference_transform = ref.transform
        reference_crs = ref.crs
        height = ref.height
        width = ref.width

    # Load and rasterize ADM2
    if not ADM2_PATH.exists():
        raise FileNotFoundError(f"ADM2 shapefile not found: {ADM2_PATH}")

    adm2 = gpd.read_file(ADM2_PATH)

    if adm2.empty:
        raise ValueError("ADM2 shapefile is empty.")

    adm2 = adm2.to_crs(reference_crs)
    adm2, adm2_name_field, adm2_pcode_field = get_adm2_fields(adm2)

    adm2["_adm2_numeric_id"] = np.arange(1, len(adm2) + 1, dtype=np.int32)

    shapes = [
        (geom, int(adm2_id))
        for geom, adm2_id in zip(adm2.geometry, adm2["_adm2_numeric_id"])
        if geom is not None and not geom.is_empty
    ]

    adm2_raster = rasterize(
        shapes=shapes,
        out_shape=(height, width),
        transform=reference_transform,
        fill=0,
        dtype="int32",
        all_touched=False
    )

    adm2_ids = sorted(adm2["_adm2_numeric_id"].tolist())

    # Precompute total valid pixels per ADM2 from mask rasters.
    # Use the union of valid pixels across all months so ADM2 denominators are stable.
    valid_union = np.zeros((height, width), dtype=bool)

    print("Calculating valid-data union across monthly masks...")

    for i, (date, mask_path) in enumerate(mask_rasters, start=1):
        with rasterio.open(mask_path) as src:
            check_alignment(
                src=src,
                reference_profile=reference_profile,
                reference_transform=reference_transform,
                reference_crs=reference_crs,
                raster_path=mask_path
            )

            mask_data = src.read(1)
            valid_union |= (mask_data != MASK_NODATA_VALUE)

    adm2_total_valid_pixels = {}

    for adm2_id in adm2_ids:
        adm2_total_valid_pixels[adm2_id] = int(((adm2_raster == adm2_id) & valid_union).sum())

    # Create monthly ADM2 drought-status table
    print("Calculating monthly ADM2 drought coverage...")

    monthly_records = []

    for i, (date, mask_path) in enumerate(mask_rasters, start=1):
        print(f"[{i}/{len(mask_rasters)}] {date.strftime('%Y-%m')}")

        with rasterio.open(mask_path) as src:
            mask_data = src.read(1)

        drought_pixels = mask_data == DROUGHT_PIXEL_VALUE
        valid_pixels = mask_data != MASK_NODATA_VALUE

        for adm2_id in adm2_ids:
            adm2_pixels = adm2_raster == adm2_id

            denominator = int((adm2_pixels & valid_pixels).sum())

            # Fallback to stable denominator if this month has zero valid pixels
            if denominator == 0:
                denominator = adm2_total_valid_pixels[adm2_id]

            if denominator == 0:
                drought_area_percent = np.nan
                is_adm2_drought = False
                drought_pixel_count = 0
            else:
                drought_pixel_count = int((adm2_pixels & drought_pixels).sum())
                drought_area_percent = drought_pixel_count / denominator * 100.0
                is_adm2_drought = drought_area_percent >= ADM2_AREA_THRESHOLD_PERCENT

            monthly_records.append({
                "date": date,
                "adm2_numeric_id": adm2_id,
                "drought_pixel_count": drought_pixel_count,
                "valid_pixel_count": denominator,
                "drought_area_percent": drought_area_percent,
                "is_adm2_drought": is_adm2_drought
            })

    monthly_df = pd.DataFrame(monthly_records)

    # Detect events per ADM2
    print("Identifying ADM2 drought events...")

    event_rows = []
    global_event_id = 1

    adm2_lookup = adm2.set_index("_adm2_numeric_id")

    for adm2_id in adm2_ids:
        adm2_monthly = monthly_df[monthly_df["adm2_numeric_id"] == adm2_id].sort_values("date")

        is_drought_series = adm2_monthly["is_adm2_drought"].to_numpy(dtype=bool)
        adm2_dates = adm2_monthly["date"].tolist()

        runs = identify_runs_for_adm2(
            dates=adm2_dates,
            is_drought_series=is_drought_series,
            min_length=MIN_CONSECUTIVE_MONTHS
        )

        adm2_row = adm2_lookup.loc[adm2_id]
        adm2_pcode = str(adm2_row[adm2_pcode_field])
        adm2_name = str(adm2_row[adm2_name_field])

        for run in runs:
            start_i = run["start_index"]
            end_i = run["end_index"]

            run_months = adm2_monthly.iloc[start_i:end_i + 1]

            mean_area_percent = float(run_months["drought_area_percent"].mean())
            max_area_percent = float(run_months["drought_area_percent"].max())
            min_area_percent = float(run_months["drought_area_percent"].min())

            # Calculate SPEI stats within this ADM2 and event period,
            # over drought pixels only.
            spei_values = []

            adm2_mask = adm2_raster == adm2_id

            for date in adm2_dates[start_i:end_i + 1]:
                spei_path = spei_by_date[date]

                with rasterio.open(spei_path) as src:
                    check_alignment(
                        src=src,
                        reference_profile=reference_profile,
                        reference_transform=reference_transform,
                        reference_crs=reference_crs,
                        raster_path=spei_path
                    )

                    spei_data, spei_valid = read_spei_valid(src)

                drought_pixels = adm2_mask & spei_valid & (spei_data <= SPEI_THRESHOLD)

                values = spei_data[drought_pixels]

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

            event_rows.append({
                "event_id": global_event_id,
                "adm2_pcode": adm2_pcode,
                "adm2_name": adm2_name,
                "start_date": run["start_date"].strftime("%Y-%m-%d"),
                "end_date": run["end_date"].strftime("%Y-%m-%d"),
                "duration_months": run["duration_months"],
                "spei_threshold": SPEI_THRESHOLD,
                "adm2_area_threshold_percent": ADM2_AREA_THRESHOLD_PERCENT,
                "min_consecutive_months": MIN_CONSECUTIVE_MONTHS,
                "mean_drought_area_percent": mean_area_percent,
                "min_drought_area_percent": min_area_percent,
                "max_drought_area_percent": max_area_percent,
                "mean_spei_drought_pixels": mean_spei,
                "min_spei_drought_pixels": min_spei,
                "max_spei_drought_pixels": max_spei
            })

            global_event_id += 1

    event_df = pd.DataFrame(event_rows)

    event_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    print("Done.")
    print(f"ADM2 drought events identified: {len(event_df)}")
    print(f"Event table saved to: {OUTPUT_CSV}")


if __name__ == "__main__":
    main()