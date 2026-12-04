# SPEI-3 step 01: Clip GMID best-fit SPEI-3 to Afghanistan

3 Dec 2026 · WIP

Script: [`scripts/SPEI-3/01_clip_spei3_gmid.py`](../../scripts/SPEI-3/01_clip_spei3_gmid.py)

## Purpose

Turn the downloaded GMID best-fit SPEI-3 bbox subsets into a clean monthly raster stack for Afghanistan, in the same form as the GDO SPEI-6 stack from step 01. Infinite values are replaced and logged.

With `--scale 6` the script does the same for GMID SPEI-6 (output `data/interim/SPEI-6_GMID_AFG_clipped/gmid_bestfit_spei06_YYYYMM01_AFG.tif`), the input for `SPEI-3/02_drought_month_share.py --scale 6`. Run of 4 Dec 2026: 360 months, 6,583 pixels, no missing values; −inf → −2.88 in 0.97 % of pixel-months, +inf → +2.88 in 0.22 %.

## Inputs

| Input | Path | Notes |
|---|---|---|
| GMID best-fit SPEI-3 | `data/input/GMID/bestfit/SPEI-03/gmid_bestfit_mon_spei_03_YYYY_AFG.nc` | 30 yearly files (1995–2024), 0.1°, from [`00_download_gmid_spei.py`](../../scripts/00_download_gmid_spei.py) |
| Afghanistan ADM0 | `data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp` | |

## Outputs

Folder: `data/interim/SPEI-3_GMID_AFG_clipped/`

| File | Content |
|---|---|
| `gmid_bestfit_spei03_YYYYMM01_AFG.tif` | One raster per month, 145 × 92 pixels, float32, nodata NaN, north-up |
| `clip_log.csv` | Per month: valid cells, missing, replaced ±inf, finite values beyond ±2.88, min and max |
| `nonfinite_cells.csv` | Every replaced ±inf cell, with month, row, column, lon, lat, old and new value |
| `qa/neg_inf_count.tif`, `qa/pos_inf_count.tif` | Months per pixel with −inf or +inf (uint16, nodata 65535) |

## Method and decisions

- **Clip:** ADM0 boundary with `all_touched=True`, cropped to its extent, as in GDO step 01. 6,583 pixels lie inside Afghanistan.
- **Infinite values:** GMID keeps ±inf on purpose for values outside the range of the fitted distribution (Noguera et al. 2026). They are replaced as Vicente-Serrano et al. (2025) suggest: −inf → −2.88 and +inf → +2.88 (a 500-year return period).
  - −2.88 is below −1.5, so these months still count as drought.
  - The QA in [C_gmid_best_fit_spei.md](../research/C_gmid_best_fit_spei.md) showed that best-fit and reference count the same drought months.
- **Finite extremes beyond ±2.88** (down to about −29) are kept. Drought months and events only use the −1.5 threshold. For intensity-based indicators, rerun with `--clamp`.
- **No aridity mask or flag** (decision of 3 Dec 2026, to keep the analysis clean). Drought shares do not differ between aridity classes.
- **Dates:** GMID's month-end time stamps become the first of the month in the file names, as for GDO.

## Results (run of 3 Dec 2026)

- Series check OK: 360 consecutive months, Jan 1995 – Dec 2024. No missing values inside Afghanistan.
- −inf → −2.88: 20,090 pixel-months (0.85 %), in 5,681 of 6,583 pixels.
- +inf → +2.88: 5,359 pixel-months (0.23 %), in 3,334 pixels.
- Finite values beyond ±2.88: 10,856 pixel-months, kept.
- Check: 1,200 random pixels in 4 months match the source NetCDF, after the ±inf replacement.

## Next steps

Done in [GMID_drought_month_share.md](GMID_drought_month_share.md): single drought months (no event rule), SPEI-3 wet season (from the FEWS NET calendar) and SPEI-6 all months.
