"""Drought recurrence (S_month) and event-month share (S_event) from the clipped GDO SPEI-6 stack.

Definitions (per pixel, see documentation/research/Predocumentation_Afghanistan_drought.md)
    valid month    SPEI-6 is finite and not nodata
    drought month  SPEI-6 <= threshold (default -1.5, severe drought or worse)
    drought event  run of >= min-months consecutive drought months (default 3). A non-drought or
                   missing month ends the run; a run still going in the last month counts.
    S_month        drought months / valid months                      (recurrence, supporting)
    S_event        months inside qualifying events / valid months     (main hazard indicator)

Season filter (--end-months)
    SPEI-6 for month m covers months m-5..m, so the filter selects SPEI-6 *end* months.
    Events are always detected on the full, uninterrupted monthly series, so persistence is not
    cut at the season boundary. The filter only decides which months are counted:
        S_month, S_event   numerator and denominator use only months whose end month is in the season
        event count        events with at least one month in the season
        max duration       full length of the longest such event (months outside the season included)
    Without --end-months all 12 months are used (the standard run).

Input
    data/interim/SPEI-6_AFG_clipped/spe06_m_gdo_YYYYMMDD_AFG.tif   (output of 01_clip_spei6_gdo.py)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp, afg_admin1.shp

Output (data/interim/drought_indicators/<label>/, e.g. label SPEI-6_below_-1.5_min_3_months[_end_03-06])
    <label>_event_month_share.tif           float32 0-1, S_event (main indicator)
    <label>_recurrence_rate_percent.tif     float32 0-100, S_month in percent
    <label>_event_count.tif                 uint16, number of events
    <label>_event_month_count.tif           uint16, counted months inside events
    <label>_max_event_duration_months.tif   uint16, longest event
    <label>_valid_month_count.tif           uint16, counted valid months
    <label>_by_calendar_month.csv           national pixel-month shares per SPEI-6 end month (all
                                            12 months, independent of the filter) to show the
                                            seasonal pattern
    <label>_event_months.csv                national table: per month, share of pixels in drought
                                            and in an event
    results/figures/drought_indicators/<label>_maps.png
    results/figures/drought_indicators/<label>_by_calendar_month.png
    Float rasters use nodata = NaN, uint16 rasters 65535, both outside Afghanistan.

Usage
    python scripts/04_drought_recurrence_event_share.py
    python scripts/04_drought_recurrence_event_share.py --end-months 3-6        # Mar-Jun end months
    python scripts/04_drought_recurrence_event_share.py --end-months 11-5       # wraps over the year end
    python scripts/04_drought_recurrence_event_share.py --threshold -1.0       # sensitivity run
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import geometry_mask

ROOT = Path(__file__).resolve().parents[1]
BOUNDARY_DIR = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp"
DEFAULT_INPUT_DIR = ROOT / "data" / "interim" / "SPEI-6_AFG_clipped"
DEFAULT_OUTPUT_DIR = ROOT / "data" / "interim" / "drought_indicators"
DEFAULT_FIG_DIR = ROOT / "results" / "figures" / "drought_indicators"

EXPECTED_MONTHS = 360
NODATA_UINT16 = 65535
MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def parse_months(text: str) -> list[int]:
    """'3-6' -> [3,4,5,6]; '11-2' -> [11,12,1,2]; '3,4,9' -> [3,4,9]; ranges and lists can be mixed."""
    months: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            a, b = (int(x) for x in part.split("-"))
            m = a
            while True:
                months.append(m)
                if m == b:
                    break
                m = m % 12 + 1
        else:
            months.append(int(part))
    if not months or any(m < 1 or m > 12 for m in months):
        raise argparse.ArgumentTypeError(f"invalid month list: {text!r}")
    return sorted(set(months))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    p.add_argument("--adm0", type=Path, default=BOUNDARY_DIR / "afg_admin0.shp")
    p.add_argument("--adm1", type=Path, default=BOUNDARY_DIR / "afg_admin1.shp")
    p.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.add_argument("--fig-dir", type=Path, default=DEFAULT_FIG_DIR)
    p.add_argument("--threshold", type=float, default=-1.5, help="drought month: SPEI-6 <= threshold (default -1.5)")
    p.add_argument("--min-months", type=int, default=3, help="minimum consecutive drought months per event (default 3)")
    p.add_argument("--end-months", type=parse_months, default=None,
                   help="count only these SPEI-6 end months, e.g. '3-6', '11-5' or '3,4,5,6' (default: all)")
    return p.parse_args()


def make_label(threshold: float, min_months: int, end_months: list[int] | None) -> str:
    label = f"SPEI-6_below_{threshold:g}_min_{min_months}_months"
    if end_months and len(end_months) < 12:
        label += "_end_" + "-".join(f"{m:02d}" for m in end_months)
    return label


def load_stack(files: list[Path]) -> tuple[np.ndarray, dict]:
    with rasterio.open(files[0]) as ref:
        profile = ref.profile.copy()
        transform, crs, shape = ref.transform, ref.crs, (ref.height, ref.width)
    stack = np.empty((len(files), *shape), dtype=np.float32)
    for i, f in enumerate(files):
        with rasterio.open(f) as src:
            if (src.height, src.width) != shape or src.transform != transform or src.crs != crs:
                sys.exit(f"ERROR: {f.name} does not align with {files[0].name}")
            data = src.read(1).astype(np.float32)
            if src.nodata is not None and not np.isnan(src.nodata):
                data[data == src.nodata] = np.nan
            stack[i] = data
    return stack, profile


def check_series(dates: list[tuple[int, int]]) -> None:
    for (y0, m0), (y1, m1) in zip(dates, dates[1:]):
        if (y1 - y0) * 12 + (m1 - m0) != 1:
            sys.exit(f"ERROR: monthly series has a gap between {y0}-{m0:02d} and {y1}-{m1:02d}")


def detect_events(drought: np.ndarray, min_months: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (in_event, run_length): per time step, whether the month belongs to a qualifying run,
    and the full length of the run it belongs to. Missing months are not drought, so they end runs."""
    n = drought.shape[0]
    fwd = np.zeros(drought.shape, dtype=np.int32)
    bwd = np.zeros(drought.shape, dtype=np.int32)
    fwd[0] = drought[0]
    for t in range(1, n):
        fwd[t] = np.where(drought[t], fwd[t - 1] + 1, 0)
    bwd[-1] = drought[-1]
    for t in range(n - 2, -1, -1):
        bwd[t] = np.where(drought[t], bwd[t + 1] + 1, 0)
    run_length = np.where(drought, fwd + bwd - 1, 0)
    return run_length >= min_months, run_length


def event_stats(in_event: np.ndarray, run_length: np.ndarray, in_season: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Count events with at least one month in the season, and the longest such event."""
    shape = in_event.shape[1:]
    count = np.zeros(shape, dtype=np.uint16)
    max_dur = np.zeros(shape, dtype=np.uint16)
    touches = np.zeros(shape, dtype=bool)
    n = in_event.shape[0]
    for t in range(n):
        touches |= in_event[t] & in_season[t]
        ends = in_event[t] & ~in_event[t + 1] if t < n - 1 else in_event[t]
        done = ends & touches
        count += done.astype(np.uint16)
        max_dur = np.where(done, np.maximum(max_dur, run_length[t]), max_dur).astype(np.uint16)
        touches &= ~ends
    return count, max_dur


def write_raster(path: Path, data: np.ndarray, profile: dict, dtype: str, nodata, tags: dict) -> None:
    p = profile.copy()
    p.update(driver="GTiff", dtype=dtype, nodata=nodata, count=1, compress="deflate",
             predictor=3 if dtype.startswith("float") else 2)
    with rasterio.open(path, "w", **p) as dst:
        dst.write(data.astype(dtype), 1)
        dst.update_tags(**tags)


def main() -> None:
    args = parse_args()
    season = args.end_months or list(range(1, 13))
    label = make_label(args.threshold, args.min_months, args.end_months)

    files = sorted(args.input_dir.glob("spe06_m_gdo_*_AFG.tif"))
    if len(files) != EXPECTED_MONTHS:
        sys.exit(f"ERROR: expected {EXPECTED_MONTHS} clipped rasters, found {len(files)} in {args.input_dir}")
    dates = [(int(f.name[12:16]), int(f.name[16:18])) for f in files]
    check_series(dates)
    cal_month = np.array([m for _, m in dates])

    stack, profile = load_stack(files)
    shape = stack.shape[1:]
    adm0 = gpd.read_file(args.adm0).to_crs(profile["crs"])
    adm1 = gpd.read_file(args.adm1).to_crs(profile["crs"])
    inside = geometry_mask(adm0.geometry, out_shape=shape, transform=profile["transform"],
                           invert=True, all_touched=True)

    valid = np.isfinite(stack) & inside[None]
    drought = valid & (stack <= args.threshold)
    in_event, run_length = detect_events(drought, args.min_months)
    in_season = np.isin(cal_month, season)[:, None, None] & np.ones(shape, dtype=bool)[None]

    n_valid = (valid & in_season).sum(0)
    n_drought = (drought & in_season).sum(0)
    n_event_months = (in_event & in_season).sum(0)
    event_count, max_duration = event_stats(in_event, run_length, in_season)

    has_data = inside & (n_valid > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        s_month = np.where(has_data, n_drought / n_valid, np.nan)
        s_event = np.where(has_data, n_event_months / n_valid, np.nan)

    # Rasters
    out_dir = args.output_dir / label
    out_dir.mkdir(parents=True, exist_ok=True)
    tags = dict(
        DROUGHT_MONTH=f"SPEI-6 <= {args.threshold:g}",
        MIN_EVENT_LENGTH_MONTHS=str(args.min_months),
        END_MONTHS_COUNTED=",".join(MONTH_ABBR[m - 1] for m in season),
        EVENT_DETECTION="full monthly series; missing month ends a run; run open at series end counts",
        PERIOD=f"{dates[0][0]}-{dates[0][1]:02d} to {dates[-1][0]}-{dates[-1][1]:02d}",
        SOURCE_DIR=str(args.input_dir.relative_to(ROOT)) if args.input_dir.is_relative_to(ROOT) else str(args.input_dir),
    )

    def u16(a):
        return np.where(has_data, a, NODATA_UINT16)

    outputs = {
        "event_month_share": (s_event, "float32", np.nan, "S_event: share of counted months inside drought events (0-1)"),
        "recurrence_rate_percent": (s_month * 100, "float32", np.nan, "S_month: share of counted months in drought (%)"),
        "event_count": (u16(event_count), "uint16", NODATA_UINT16, "number of drought events with >= 1 counted month"),
        "event_month_count": (u16(n_event_months), "uint16", NODATA_UINT16, "counted months inside drought events"),
        "max_event_duration_months": (u16(max_duration), "uint16", NODATA_UINT16, "longest drought event (full length)"),
        "valid_month_count": (u16(n_valid), "uint16", NODATA_UINT16, "counted valid months"),
    }
    written = []
    for name, (data, dtype, nodata, desc) in outputs.items():
        path = out_dir / f"{label}_{name}.tif"
        write_raster(path, data, profile, dtype, nodata, {**tags, "DESCRIPTION": desc})
        written.append(path)

    # National share per SPEI-6 end month (all 12 months, independent of the filter)
    by_month_rows = []
    for m in range(1, 13):
        sel = cal_month == m
        v = valid[sel].sum()
        by_month_rows.append([m, MONTH_ABBR[m - 1], int(v), drought[sel].sum() / v, in_event[sel].sum() / v, m in season])
    path = out_dir / f"{label}_by_calendar_month.csv"
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["end_month", "name", "valid_pixel_months", "drought_share", "event_month_share", "counted"])
        w.writerows([r[:3] + [round(r[3], 4), round(r[4], 4), r[5]] for r in by_month_rows])
    written.append(path)

    # National monthly table: share of Afghan pixels in drought and in an event
    n_inside = inside.sum()
    path = out_dir / f"{label}_event_months.csv"
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "counted", "pixels_valid", "share_pixels_drought", "share_pixels_in_event"])
        for t, (y, m) in enumerate(dates):
            nv = int(valid[t].sum())
            w.writerow([f"{y}-{m:02d}", m in season, nv,
                        round(drought[t].sum() / max(nv, 1), 4), round(in_event[t].sum() / max(nv, 1), 4)])
    written.append(path)

    # Figures
    args.fig_dir.mkdir(parents=True, exist_ok=True)
    left, bottom, right, top = rasterio.transform.array_bounds(shape[0], shape[1], profile["transform"])
    extent = (left, right, bottom, top)
    season_txt = "all end months" if len(season) == 12 else "end months " + ", ".join(MONTH_ABBR[m - 1] for m in season)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.6))
    for ax, data, title in ((axes[0], s_event * 100, "Event-month share S_event (%)"),
                            (axes[1], s_month * 100, f"Recurrence S_month (%, SPEI-6 ≤ {args.threshold:g})")):
        img = ax.imshow(np.ma.masked_invalid(data), extent=extent, cmap="OrRd", interpolation="nearest",
                        vmin=0, vmax=np.nanpercentile(np.r_[s_event[has_data], s_month[has_data]] * 100, 99.5))
        adm1.boundary.plot(ax=ax, color="white", linewidth=0.4)
        adm0.boundary.plot(ax=ax, color="black", linewidth=0.8)
        fig.colorbar(img, ax=ax, shrink=0.8)
        vals = data[has_data]
        ax.set_title(f"{title}\nmin {vals.min():.1f}, mean {vals.mean():.1f}, max {vals.max():.1f}")
        ax.set_xlabel("Longitude (°E)", fontsize=10)  # set after the geopandas plots, which overwrite labels
        ax.set_ylabel("")
    axes[0].set_ylabel("Latitude (°N)", fontsize=10)
    fig.suptitle(f"GDO SPEI-6, Afghanistan 1996–2025 · events ≥ {args.min_months} months · {season_txt}")
    fig.tight_layout()
    p = args.fig_dir / f"{label}_maps.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = np.arange(12)
    ds = [r[3] * 100 for r in by_month_rows]
    es = [r[4] * 100 for r in by_month_rows]
    ax.bar(x - 0.2, ds, width=0.38, color="#c2562b", label=f"drought months (SPEI-6 ≤ {args.threshold:g})")
    ax.bar(x + 0.2, es, width=0.38, color="#e8a581", label=f"months inside events (≥ {args.min_months} months)")
    expected = 0.5 * math.erfc(-args.threshold / math.sqrt(2)) * 100
    ax.axhline(expected, color="#555555", linewidth=1, linestyle="--",
               label=f"{expected:.1f} % expected in the baseline (standard normal)")
    ax.set_xticks(x, MONTH_ABBR)
    ax.set_xlabel("SPEI-6 end month (window = this month and the 5 before)")
    ax.set_ylabel("share of pixel-months (%)")
    ax.set_title("Drought share by SPEI-6 end month, Afghanistan 1996–2025")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5")
    ax.set_axisbelow(True)
    ax.set_ylim(0, max(ds) * 1.3)
    ax.legend(frameon=False, loc="upper left", ncol=2, fontsize=9)
    fig.tight_layout()
    p = args.fig_dir / f"{label}_by_calendar_month.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    written.append(p)

    # Report
    vals_e, vals_m = s_event[has_data] * 100, s_month[has_data] * 100
    print(f"Run: {label}  ({season_txt})")
    print(f"Pixels: {int(has_data.sum())}, counted valid months per pixel: {n_valid[has_data].min()}-{n_valid[has_data].max()}")
    print(f"S_event %: min {vals_e.min():.2f}, mean {vals_e.mean():.2f}, max {vals_e.max():.2f}")
    print(f"S_month %: min {vals_m.min():.2f}, mean {vals_m.mean():.2f}, max {vals_m.max():.2f}")
    print(f"Events per pixel: min {event_count[has_data].min()}, mean {event_count[has_data].mean():.1f}, "
          f"max {event_count[has_data].max()}; pixels with 0 events: {int((event_count[has_data] == 0).sum())}")
    print(f"Longest event: {max_duration[has_data].max()} months")
    print("Share by end month (drought / in event, %): " + ", ".join(
        f"{r[1]} {r[3] * 100:.1f}/{r[4] * 100:.1f}" for r in by_month_rows))
    print("\nWritten:\n  " + "\n  ".join(str(p) for p in written))


if __name__ == "__main__":
    main()
