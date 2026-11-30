from pathlib import Path
import pandas as pd


# ============================================================
# User settings
# ============================================================

BASE_DIR = Path(".")

INPUT_CSV = (
    BASE_DIR
    / "FAO_ASIS_GAUL_dekadal"
    / "Myanmar_GAUL2_ASI_D_cropland_dekadal_1996_2025.csv"
)

OUTPUT_DIR = BASE_DIR / "FAO_ASIS_GAUL_events"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Event definition
ASI_THRESHOLD = 30.0
MIN_CONSECUTIVE_DEKADS = 9

# Use mean because the raster is an administrative-unit product
# summarized over GAUL2 polygons.
ASI_VALUE_COLUMN = "asi_mean"

OUTPUT_LABEL = "FAO_ASIS_ASI_D_cropland_gt_30_min_9_dekads"
OUTPUT_CSV = OUTPUT_DIR / f"{OUTPUT_LABEL}_GAUL2_event_table.csv"


# ============================================================
# Helper functions
# ============================================================

def dekad_sequence_number(row):
    """
    Converts year-month-dekad to a continuous dekad index.

    Example:
    1996 Jan D1, D2, D3, Feb D1...
    become consecutive integers.

    This lets us detect whether two records are consecutive dekads,
    including December to January transitions.
    """
    return (
        int(row["year"]) * 36
        + (int(row["month"]) - 1) * 3
        + int(row["dekad_number"])
    )


def identify_runs(sequence_numbers, active_series, min_length):
    """
    Identifies consecutive active dekadal runs.

    A run breaks if:
    - current dekad is not active, or
    - current dekad is not consecutive with previous dekad.
    """
    events = []
    run_start = None

    for i, active in enumerate(active_series):
        if i > 0:
            consecutive = (sequence_numbers[i] - sequence_numbers[i - 1]) == 1
        else:
            consecutive = True

        # Break existing run if the dekad sequence has a gap
        if i > 0 and not consecutive and run_start is not None:
            run_end = i - 1
            run_length = run_end - run_start + 1

            if run_length >= min_length:
                events.append((run_start, run_end, run_length))

            run_start = None

        # Start a run
        if active and run_start is None:
            run_start = i

        # End a run
        if not active and run_start is not None:
            run_end = i - 1
            run_length = run_end - run_start + 1

            if run_length >= min_length:
                events.append((run_start, run_end, run_length))

            run_start = None

        # Handle final dekad
        if i == len(active_series) - 1 and active and run_start is not None:
            run_end = i
            run_length = run_end - run_start + 1

            if run_length >= min_length:
                events.append((run_start, run_end, run_length))

            run_start = None

    return events


# ============================================================
# Main processing
# ============================================================

if not INPUT_CSV.exists():
    raise FileNotFoundError(f"Input CSV not found: {INPUT_CSV}")

df = pd.read_csv(INPUT_CSV)

# Parse dates
df["date"] = pd.to_datetime(df["date"])

# Ensure numeric columns
numeric_cols = [
    "year",
    "month",
    "dekad_number",
    "asi_mean",
    "asi_min",
    "asi_max"
]

for col in numeric_cols:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

required_cols = [
    "ADM2_CODE",
    "ADM2_NAME",
    "ADM1_CODE",
    "ADM1_NAME",
    "ADM0_CODE",
    "ADM0_NAME",
    "year",
    "month",
    "dekad_number",
    ASI_VALUE_COLUMN
]

missing = [col for col in required_cols if col not in df.columns]
if missing:
    raise ValueError(f"Missing required columns in input CSV: {missing}")

# Drop rows without valid ASI or dekad metadata
df = df.dropna(subset=["year", "month", "dekad_number", ASI_VALUE_COLUMN]).copy()

# Continuous dekad sequence
df["dekad_sequence"] = df.apply(dekad_sequence_number, axis=1)

# Define drought dekad
df["asi_drought"] = df[ASI_VALUE_COLUMN] > ASI_THRESHOLD

group_cols = [
    "ADM2_CODE",
    "ADM2_NAME",
    "ADM1_CODE",
    "ADM1_NAME",
    "ADM0_CODE",
    "ADM0_NAME"
]

event_rows = []
event_id = 1

for keys, group in df.groupby(group_cols, dropna=False):
    group = group.sort_values("dekad_sequence").reset_index(drop=True)

    sequence_numbers = group["dekad_sequence"].to_numpy()
    active = group["asi_drought"].fillna(False).to_numpy(dtype=bool)

    runs = identify_runs(
        sequence_numbers=sequence_numbers,
        active_series=active,
        min_length=MIN_CONSECUTIVE_DEKADS
    )

    for start_i, end_i, duration in runs:
        run_df = group.iloc[start_i:end_i + 1]

        event_rows.append({
            "asi_event_id": event_id,

            "gaul_adm2_code": keys[0],
            "gaul_adm2_name": keys[1],
            "gaul_adm1_code": keys[2],
            "gaul_adm1_name": keys[3],
            "gaul_adm0_code": keys[4],
            "gaul_adm0_name": keys[5],

            "start_date": run_df["date"].iloc[0].strftime("%Y-%m-%d"),
            "end_date": run_df["date"].iloc[-1].strftime("%Y-%m-%d"),
            "start_year": int(run_df["year"].iloc[0]),
            "end_year": int(run_df["year"].iloc[-1]),
            "start_month": int(run_df["month"].iloc[0]),
            "end_month": int(run_df["month"].iloc[-1]),
            "start_dekad": str(run_df["dekad"].iloc[0]),
            "end_dekad": str(run_df["dekad"].iloc[-1]),

            "duration_dekads": duration,
            "approx_duration_months": duration / 3.0,

            "asi_threshold": ASI_THRESHOLD,
            "min_consecutive_dekads": MIN_CONSECUTIVE_DEKADS,
            "asi_value_column": ASI_VALUE_COLUMN,

            "mean_asi": float(run_df[ASI_VALUE_COLUMN].mean()),
            "min_asi": float(run_df[ASI_VALUE_COLUMN].min()),
            "max_asi": float(run_df[ASI_VALUE_COLUMN].max()),

            "mean_asi_min": float(run_df["asi_min"].mean()),
            "mean_asi_max": float(run_df["asi_max"].mean()),
            "max_asi_max": float(run_df["asi_max"].max()),

            "dekads_in_event": "; ".join(
                run_df["year"].astype(int).astype(str)
                + "-"
                + run_df["month"].astype(int).astype(str).str.zfill(2)
                + "-"
                + run_df["dekad"].astype(str)
            )
        })

        event_id += 1

event_df = pd.DataFrame(event_rows)
event_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

print("Done.")
print(f"Input GAUL-dekad rows: {len(df)}")
print(f"GAUL ASI-D drought events identified: {len(event_df)}")
print(f"Saved to: {OUTPUT_CSV}")

if len(event_df) > 0:
    print("\nDuration summary:")
    print(event_df["duration_dekads"].describe())

    print("\nASI summary:")
    print(event_df[["mean_asi", "min_asi", "max_asi"]].describe())