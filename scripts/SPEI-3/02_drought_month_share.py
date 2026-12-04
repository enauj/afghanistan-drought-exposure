"""GMID SPEI-3 or SPEI-6 drought-month share for a season of end months (or all months).

Input
    data/interim/SPEI-<scale>_GMID_AFG_clipped/gmid_bestfit_speiNN_YYYYMMDD_AFG.tif
        (output of SPEI-3/01_clip_spei3_gmid.py [--scale 6], 1995-2024)
    data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp, afg_admin1.shp   (maps only)

Output
    data/interim/SPEI-<scale>_indicators/<label>/
        <label>_drought_month_share_percent.tif   S_month: counted months with SPEI <= threshold / valid counted months
        <label>_drought_month_count.tif           counted drought months (uint16)
        <label>_valid_month_count.tif             valid counted months (uint16)
        <label>_by_year.csv                       per season year: national share of counted pixel-months in drought
        <label>_by_calendar_month.csv             per end month (all 12): national share of drought months
    results/figures/GMID/SPEI-<scale>/<label>_maps.png, <label>_by_year.png, <label>_by_calendar_month.png

Definitions (per 0.1 deg pixel)
    - Drought month: SPEI <= threshold (default -1.5). SPEI-k for month m covers months m-k+1..m, so one drought month
      already means a severe k-month accumulated deficit. No minimum run length is applied, for SPEI-3 or SPEI-6
      (the GDO SPEI-6 step 04 keeps its >= 3-month event rule for the Myanmar comparison).
    - Season: a set of end months, chosen by the months the SPEI window covers. Wet months are Oct-May, dry
      months Jun-Sep (FEWS NET: precipitation Oct-May, mostly Jan-May; Jun-Sep is near rainless). Presets (--season):
          wet      windows entirely in the wet season    SPEI-3: Dec-May (Oct-Dec .. Mar-May); SPEI-6: Mar-May
          no-dry   all windows except those mostly in    SPEI-3: Nov-Jun (Sep-Nov .. Apr-Jun);
                   dry months (> half of the window)     SPEI-6: Dec-Aug (Jul-Dec .. Mar-Aug)
          all      every month
      or any custom list with --end-months (e.g. 12-5, 11-2, 3,4,5).
    - S_month = counted drought months / valid counted months (percent). Expected value in a stationary climate
      is about 6.7 % (P(Z <= -1.5)).
    - By year: national share of counted pixel-months in drought per season year. Seasons that wrap over the year
      end (e.g. 12-5) belong to the year of their last month; incomplete seasons at the series ends are skipped.
    - The earlier drought-year indicator (seasons with >= 1 drought month) was dropped (2026-12-04).

Usage
    python scripts/SPEI-3/02_drought_month_share.py --season wet                # SPEI-3, main run
    python scripts/SPEI-3/02_drought_month_share.py --season no-dry
    python scripts/SPEI-3/02_drought_month_share.py --scale 6 --season all      # SPEI-6, main run
    python scripts/SPEI-3/02_drought_month_share.py --scale 6 --season no-dry
    python scripts/SPEI-3/02_drought_month_share.py --end-months 3-5 --threshold -1.0
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from figure_style import plot_by_month, plot_by_year, plot_maps  # noqa: E402

DEFAULT_ADM0 = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin0.shp"
DEFAULT_ADM1 = ROOT / "data" / "input" / "admin_boundaries" / "afg_admin_boundaries.shp" / "afg_admin1.shp"
SEASONS = ("wet", "no-dry", "all")
DRY_MONTHS = {6, 7, 8, 9}  # near-rainless; wet season Oct-May (FEWS NET)
MONTH_ABBR = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
U16_NODATA = 65535
# Documented droughts by harvest year (FAO GIEWS, OCHA/ReliefWeb, FEWS NET); sources and regions in
# documentation/WIP_documentation/GMID_drought_month_share.md. Shown as markers on the by-year charts.
REPORTED_DROUGHTS = {
    2000: "severe", 2001: "severe", 2004: "severe", 2006: "severe", 2008: "severe", 2011: "severe",
    2018: "severe", 2021: "severe", 2022: "severe",
    1999: "moderate", 2002: "moderate", 2017: "moderate", 2023: "moderate", 2024: "moderate",
}


def parse_months(text: str) -> list[int]:
    """'3-6' -> [3,4,5,6]; '11-2' -> [11,12,1,2]; '3,4,5' -> [3,4,5]. Order follows the season."""
    months: list[int] = []
    try:
        for part in text.split(","):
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
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid month list: {text!r}") from None
    if not months or any(not 1 <= m <= 12 for m in months) or len(set(months)) != len(months):
        raise argparse.ArgumentTypeError(f"invalid month list: {text!r}")
    return months


def window_months(m: int, scale: int) -> list[int]:
    """Calendar months covered by the SPEI-<scale> value of end month m."""
    return [(m - i - 1) % 12 + 1 for i in range(scale)]


def season_months(season: str, scale: int) -> list[int]:
    """End months of a preset season, in season order (a season that wraps over the year end starts before Jan)."""
    if season == "all":
        return list(range(1, 13))
    if season == "wet":
        keep = {m for m in range(1, 13) if not set(window_months(m, scale)) & DRY_MONTHS}
    else:  # no-dry
        keep = {m for m in range(1, 13) if 2 * len(set(window_months(m, scale)) & DRY_MONTHS) <= scale}
    start = next(m for m in sorted(keep) if (m - 2) % 12 + 1 not in keep)
    return [(start + i - 1) % 12 + 1 for i in range(12) if (start + i - 1) % 12 + 1 in keep]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scale", type=int, choices=(3, 6), default=3, help="SPEI time scale in months (default 3)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--season", choices=SEASONS, help="preset season (see above)")
    g.add_argument("--end-months", type=parse_months, help="custom end months, e.g. 12-5, 11-2 or 3,4,5")
    p.add_argument("--threshold", type=float, default=-1.5, help="drought month: SPEI <= threshold (default -1.5)")
    p.add_argument("--input-dir", type=Path, help="default data/interim/SPEI-<scale>_GMID_AFG_clipped")
    p.add_argument("--adm0", type=Path, default=DEFAULT_ADM0)
    p.add_argument("--adm1", type=Path, default=DEFAULT_ADM1)
    p.add_argument("--output-dir", type=Path, help="default data/interim/SPEI-<scale>_indicators")
    p.add_argument("--fig-dir", type=Path, help="default results/figures/GMID/SPEI-<scale>")
    args = p.parse_args()
    args.input_dir = args.input_dir or ROOT / "data" / "interim" / f"SPEI-{args.scale}_GMID_AFG_clipped"
    args.output_dir = args.output_dir or ROOT / "data" / "interim" / f"SPEI-{args.scale}_indicators"
    args.fig_dir = args.fig_dir or ROOT / "results" / "figures" / "GMID" / f"SPEI-{args.scale}"
    return args


def make_label(scale: int, season: str | None, months: list[int], threshold: float) -> str:
    if season == "all":
        return f"SPEI-{scale}_all_months_below_{threshold:g}"
    contiguous = all(b == a % 12 + 1 for a, b in zip(months, months[1:]))
    ends = f"{months[0]:02d}-{months[-1]:02d}" if contiguous else "-".join(f"{m:02d}" for m in months)
    return f"SPEI-{scale}_{season or 'custom'}_end_{ends}_below_{threshold:g}"


def load_stack(input_dir: Path, scale: int):
    pattern = re.compile(rf"gmid_bestfit_spei{scale:02d}_(\d{{4}})(\d{{2}})01_AFG\.tif$")
    files = []
    for f in sorted(input_dir.glob(f"gmid_bestfit_spei{scale:02d}_*_AFG.tif")):
        m = pattern.search(f.name)
        if m:
            files.append(((int(m.group(1)), int(m.group(2))), f))
    if not files:
        sys.exit(f"ERROR: no SPEI-{scale} rasters in {input_dir}")
    dates = [d for d, _ in files]
    for (y0, m0), (y1, m1) in zip(dates, dates[1:]):
        if (y1 - y0) * 12 + (m1 - m0) != 1:
            sys.exit(f"ERROR: monthly series has a gap between {y0}-{m0:02d} and {y1}-{m1:02d}")
    with rasterio.open(files[0][1]) as ref:
        profile, shape = ref.profile.copy(), (ref.height, ref.width)
        transform, bounds = ref.transform, ref.bounds
    stack = np.empty((len(files), *shape), dtype=np.float32)
    for i, (_, f) in enumerate(files):
        with rasterio.open(f) as src:
            if src.transform != transform or (src.height, src.width) != shape:
                sys.exit(f"ERROR: {f.name} does not align with {files[0][1].name}")
            stack[i] = src.read(1)
    return stack, dates, profile, bounds


def season_years(dates: list[tuple[int, int]], months: list[int]) -> np.ndarray:
    """Season year per time step (-1 outside the season). A wrapping season belongs to the year of its last month."""
    last = months[-1]
    wraps = months != sorted(months)
    out = np.full(len(dates), -1)
    for i, (y, m) in enumerate(dates):
        if m in months:
            out[i] = y + 1 if (wraps and m > last) else y
    return out


def window(m: int, scale: int) -> str:
    """'Jan–Mar' for SPEI-3 ending in March."""
    return f"{MONTH_ABBR[(m - scale) % 12]}–{MONTH_ABBR[m - 1]}"


def write_tif(path: Path, data: np.ndarray, profile: dict, dtype: str, nodata, tags: dict) -> None:
    prof = profile.copy()
    prof.update(dtype=dtype, nodata=nodata, count=1, compress="deflate", predictor=3 if dtype.startswith("float") else 2)
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(data.astype(dtype), 1)
        dst.update_tags(**tags)


def main() -> None:
    args = parse_args()
    k = args.scale
    months = season_months(args.season, k) if args.season else args.end_months
    label = make_label(k, args.season, months, args.threshold)
    out_dir = args.output_dir / label
    out_dir.mkdir(parents=True, exist_ok=True)
    args.fig_dir.mkdir(parents=True, exist_ok=True)

    stack, dates, profile, bounds = load_stack(args.input_dir, k)
    valid = np.isfinite(stack)
    inside = valid.any(0)
    drought = (stack <= args.threshold) & valid
    cal_month = np.array([m for _, m in dates])

    # S_month
    in_season = np.isin(cal_month, months)
    n_valid = valid[in_season].sum(0)
    n_drought = drought[in_season].sum(0)
    s_month = np.where(n_valid > 0, 100 * n_drought / np.maximum(n_valid, 1), np.nan)

    # season years: only complete seasons (all season months present in the series)
    syear = season_years(dates, months)
    years = [y for y in sorted(set(syear[syear >= 0])) if (syear == y).sum() == len(months)]

    tags = {
        "INDEX": f"GMID best-fit SPEI-{k} (Noguera et al. 2026), -inf/+inf replaced by -2.88/+2.88 in SPEI-3/01",
        "THRESHOLD": f"SPEI-{k} <= {args.threshold}",
        "MIN_RUN_LENGTH": "none (single months)",
        "SEASON": args.season or "custom",
        "END_MONTHS": ",".join(MONTH_ABBR[m - 1] for m in months),
        "PERIOD": f"{dates[0][0]}-{dates[0][1]:02d} to {dates[-1][0]}-{dates[-1][1]:02d}",
        "SEASON_YEARS": f"{years[0]}-{years[-1]} ({len(years)} complete seasons)",
    }

    def f32(a):
        return np.where(inside, a, np.nan)

    def u16(a):
        return np.where(inside, a, U16_NODATA)

    write_tif(out_dir / f"{label}_drought_month_share_percent.tif", f32(s_month), profile, "float32", np.nan, tags)
    write_tif(out_dir / f"{label}_drought_month_count.tif", u16(n_drought), profile, "uint16", U16_NODATA, tags)
    write_tif(out_dir / f"{label}_valid_month_count.tif", u16(n_valid), profile, "uint16", U16_NODATA, tags)

    # national tables
    n_px = int(inside.sum())
    by_year = pd.DataFrame({
        "season_year": years,
        "drought_month_share_percent": [
            100 * drought[syear == y][:, inside].sum() / valid[syear == y][:, inside].sum() for y in years],
    }).round(2)
    by_year.to_csv(out_dir / f"{label}_by_year.csv", index=False)
    by_cal = pd.DataFrame({
        "end_month": MONTH_ABBR,
        "in_season": [m in months for m in range(1, 13)],
        "drought_month_percent": [100 * drought[cal_month == m][:, inside].sum() / valid[cal_month == m][:, inside].sum()
                                  for m in range(1, 13)],
    }).round(2)
    by_cal.to_csv(out_dir / f"{label}_by_calendar_month.csv", index=False)

    # figures
    adm0 = gpd.read_file(args.adm0).to_crs(4326)
    adm1 = gpd.read_file(args.adm1).to_crs(4326)
    extent = (bounds.left, bounds.right, bounds.bottom, bounds.top)
    period = f"{years[0]}–{years[-1]}"
    expected = 0.5 * math.erfc(-args.threshold / math.sqrt(2)) * 100
    footer = (f"Source: GMID best-fit SPEI-{k} (Noguera et al. 2026, 0.1°), {period}. Boundaries: OCHA COD-AB. "
              f"Expected share in a normal climate: {expected:.1f} %.")
    if args.season == "all":
        season_txt, subtitle = "all months", f"SPEI-{k} ≤ {args.threshold:g}, every month ({k}-month windows)"
        map_title = f"How often is Afghanistan in severe drought? GMID SPEI-{k}"
        panel, ylabel = "Drought months (S_month), all months", "% of pixel-months"
    else:
        name = {"wet": "wet season", "no-dry": "dry-season windows excluded"}.get(args.season, "custom season")
        season_txt = f"{MONTH_ABBR[months[0] - 1]}–{MONTH_ABBR[months[-1] - 1]} end months"
        subtitle = (f"SPEI-{k} ≤ {args.threshold:g}, {season_txt} "
                    f"({k}-month windows {window(months[0], k)} to {window(months[-1], k)})")
        map_title = f"How often is Afghanistan in severe drought? GMID SPEI-{k}"
        panel, ylabel = f"Drought months (S_month), {name}", "% of counted pixel-months"
    plot_maps([(f32(s_month), panel, subtitle)], extent, adm0, adm1, title=map_title,
              cbar_label=f"% of {'' if args.season == 'all' else 'counted '}months, {period}", footer=footer,
              path=args.fig_dir / f"{label}_maps.png")
    plot_by_year(years, by_year.drought_month_share_percent.to_numpy(), expected,
                 args.fig_dir / f"{label}_by_year.png",
                 title=f"Share of Afghanistan in severe drought per year, GMID SPEI-{k} ≤ {args.threshold:g}, {season_txt}",
                 ylabel=ylabel, footer=footer + " Reported droughts: FAO GIEWS, OCHA, FEWS NET.",
                 reported=REPORTED_DROUGHTS)
    plot_by_month(MONTH_ABBR, by_cal.drought_month_percent.to_numpy(), by_cal.in_season.to_numpy(), expected,
                  args.fig_dir / f"{label}_by_calendar_month.png",
                  title=f"Share of Afghanistan in severe drought by end month, GMID SPEI-{k} ≤ {args.threshold:g}",
                  xlabel=f"SPEI-{k} end month (window = this month and the {k - 1} before)", footer=footer)

    # summary
    s = s_month[inside]
    top = by_year.nlargest(5, "drought_month_share_percent")
    print(f"{label}: {len(months)} end months ({tags['END_MONTHS']}), {len(years)} seasons {years[0]}-{years[-1]}, "
          f"{n_px} pixels")
    print(f"  S_month          mean {s.mean():.1f} %  (range {s.min():.1f}-{s.max():.1f} %)")
    print("  driest seasons:  " + ", ".join(f"{int(r.season_year)} ({r.drought_month_share_percent:.0f} %)"
                                            for r in top.itertuples()))
    print("  by end month:    " + ", ".join(f"{r.end_month} {r.drought_month_percent:.1f}" for r in by_cal.itertuples()))
    print(f"  outputs: {out_dir}")


if __name__ == "__main__":
    main()
