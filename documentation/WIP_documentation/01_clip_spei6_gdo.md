# Step 01: Clip GDO SPEI-6 to Afghanistan

30 Nov 2026 · @Elias Naujoks · WIP

Script: [`scripts/01_clip_spei6_gdo.py`](../../scripts/01_clip_spei6_gdo.py)

## Purpose

Cut the 360 global monthly GDO SPEI-6 rasters (Jan 1996 – Dec 2025) down to Afghanistan, so that all later steps work on a small, consistent stack instead of 1.9 GB of global files.

## Inputs

| Input | Path | Notes |
|---|---|---|
| GDO SPEI-6 (ERA5), v1.0.0 | `data/input/SPEI-6/spe06_m_gdo_YYYYMMDD_m_100_z0N.tif` | 360 global GeoTIFFs, 0.25°, EPSG:4326, float64. Downloaded as 30 yearly zips from the [GDO download portal](https://drought.emergency.copernicus.eu/tumbo/gdo/download/) on 30 Nov 2026. CC BY 4.0, © European Union. |
| Afghanistan ADM0 | `data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp` | OCHA COD-AB, version v04, valid from 23 Jun 2026. One polygon, EPSG:4326. |

The global input files were deleted after clipping to save disk space. To rerun this step, download them again from the GDO portal.

## Outputs

Folder: `data/interim/SPEI-6_AFG_clipped/`

| File | Content |
|---|---|
| `spe06_m_gdo_YYYYMMDD_AFG.tif` | 360 clipped rasters, 59 × 37 pixels, float32, nodata = NaN. Original GDO metadata is kept; the clipping settings are added as tags. |
| `clip_log.csv` | One row per month: source file, valid cells, NaN cells, replaced −inf and +inf cells |
| `nonfinite_cells.csv` | Every replaced cell: month, row, column, lon, lat, original and new value |
| `copyright.txt` | GDO licence notice, copied from the source zips |

## How to run

```powershell
C:\Users\enauj\.venvs\afg-drought\Scripts\Activate.ps1
python scripts/01_clip_spei6_gdo.py              # skips months that already exist
python scripts/01_clip_spei6_gdo.py --overwrite  # redo all months
python scripts/01_clip_spei6_gdo.py --overwrite --neg-inf-floor -2.5
```

## Method and decisions

**Clipping.** Each raster is cropped to the ADM0 bounding box; pixels outside the boundary are set to NaN. `all_touched=True` keeps every pixel that touches the boundary, so border districts keep their partly covered pixels. Weighting by the covered fraction happens later in the zonal statistics (exactextract), not here.

**Data type.** Stored as float32 instead of the source float64. The extra precision has no meaning for SPEI and halves the file size.

**Series check.** The script stops if any month between Jan 1996 and Dec 2025 is missing, if a month exists twice, or if a month's grid does not line up with the first month's.

**Two GDO processing runs.** 342 months come from the `_z01` run (produced May 2025) and 18 months in 2024–25 from the `_z02` run (produced Dec 2025). Both are marked `UPDATE_STATUS = final`, product version 1.0.0, on the same grid. They are what the GDO portal serves for those months, so both are accepted. The run each month comes from is recorded in `clip_log.csv`.

| `_z02` months |
|---|
| 2024: Jan–Jun, Oct–Dec |
| 2025: Jan–Mar, May–Sep, Nov |

**−inf values set to −3.0.** 23 pixel-months inside Afghanistan are −inf in the source:

| Month | Cells | Area |
|---|---|---|
| Feb 2021 | 4 | Around 69.6–70.1°E, 33.1–33.4°N (Paktia / Khost) |
| Oct 2025 | 5 | Badakhshan, around 71.1–71.6°E, 37.4–37.6°N, plus one cell at 74.4°E |
| Nov 2025 | 14 | Badakhshan, 70.9–71.6°E, 37.1–38.4°N, plus two cells at 67.1–67.4°E, 33.1°N |

These cells sit in the core of extreme droughts: their neighbours in the same month range from −4 to −7. The −inf means the water balance lies below the range the fitted distribution can express, not that data is missing. Setting them to NaN would count them as missing months, and since a missing month ends an event run, the 2025 Badakhshan drought would be split at its peak. They are therefore set to a floor of −3.0. In event detection every value ≤ −1.5 is treated the same, so the exact floor only affects averages of raw SPEI values. The floor must be ≤ −1.5; the script refuses anything higher. +inf cells (none found) would be set to NaN.

The first run on 30 Nov 2026 set the −inf cells to NaN. The three affected months were then recomputed with the updated script from the original source files and replaced; only the 23 cells changed (NaN → −3.0).

## Results

- 360 of 360 months clipped, 4.5 MB in total (source: 1.9 GB)
- Grid: 59 × 37 pixels at 0.25°, extent 60.25–75.0°E, 29.25–38.5°N
- 1,126 valid pixels in every month. GDO masks no pixel over Afghanistan, including the south-western deserts, so the planned "fewer than 300 valid months" filter removes nothing. Very dry pixels still need a check of how stable their SPEI values are.
- 23 −inf cells replaced in 3 months, no +inf

## Known limitations and to-dos

- `clip_log.csv` only lists the months processed in the current run. A run that skips some existing months writes a partial log; use `--overwrite` for a complete one.
- Period (1996–2025) and file paths are set in the script. Move them to a shared `config.yaml` once more scripts exist.
- Download step is manual. A download script with checksums would make the step fully reproducible.
- Check the GDO SPEI factsheet for the baseline period (1991–2020 assumed) and how GDO handles −inf.
