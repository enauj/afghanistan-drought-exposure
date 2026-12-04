# Afghanistan drought exposure

Drought hazard and exposure indicators per ADM2 district for the HeiGIT Afghanistan risk assessment (for Welthungerhilfe).

- **Hazard:** frequency of persistent severe drought from GDO SPEI-6 (ERA5, 0.25°, monthly, Jan 1996 – Dec 2025). A drought event is at least 3 consecutive months with SPEI-6 ≤ −1.5. The main indicator is the event-month share (S_event): months inside events / valid months.
- **Exposure:** population per drought exposure class and the Drought-Exposed Population Index (DPI), carried over from the Myanmar risk assessment. Not built yet; see [Exposure calculation research](documentation/research/Exposure%20calculation%20research.md).

## Preliminary results (30 Nov 2026)

**Status:** the Afghanistan run with the Myanmar method is almost complete. Clipping, QA and the hazard rasters are done. Only the population weighting (DPI per ADM2 district, step 05) is missing.

### Hazard

| Run                         | Mean S_event (range) | Mean S_month (range) | Events per pixel, mean (range) |
|-----------------------------|----------------------|----------------------|--------------------------------|
| All months (Myanmar method) | 7.3 % (1.1–15.6 %)   | 9.9 % (4.4–16.7 %)   | 5.3 (1–9)                      |
| End months Mar–Jun only     | 7.9 % (0.0–15.8 %)   | 10.1 % (2.5–16.7 %)  | 3.7 (0–7)                      |

S_event is the share of months inside drought events. S_month is the share of months with SPEI-6 ≤ −1.5.

![S_event and S_month, all months](results/figures/drought_indicators/SPEI-6_below_-1.5_min_3_months_maps.png)

![S_event and S_month, Mar–Jun end months](results/figures/drought_indicators/SPEI-6_below_-1.5_min_3_months_end_03-04-05-06_maps.png)

- **Spatial pattern:**
  - With all months, the highest shares are in the west (Herat and northern Farah, along the Iranian border) and along the northern border.
  - The hyper-arid south (Registan) has the lowest shares.
  - Counting only the Mar–Jun end months, which matter most for rainfed wheat and pasture, moves the hotspots to the northern rainfed belt and the central highlands.
  - The pixel rankings of the two runs correlate at 0.78 (Spearman).
- **Every month of the year has more drought months than the 6.7 % expected in the baseline**, so 1996–2025 was drier than normal.
- **The dry season does not show a higher drought share** than the growing season.

![Drought share by SPEI-6 end month](results/figures/drought_indicators/SPEI-6_below_-1.5_min_3_months_by_calendar_month.png)

- **No desert artefacts in GDO:**
  - All 1,126 pixels have valid values in all 360 months ([map](results/figures/qa/SPEI-6_valid_month_count.png)).
  - SPEI-6 > 3 occurs in only 20 pixels, in 5 months (2022 and 2024 wet spells in Kandahar and the north-east), not in the deserts ([map](results/figures/qa/SPEI-6_above_3_month_count.png)).

### Problem: the classes do not reflect how dry Afghanistan is

The Myanmar exposure classes (0–5 / 5–10 / 10–15 / > 15 % of months in drought events) give nearly the same picture in both countries:

- **S_event is similar in both:** a mean of 7.3 % in Afghanistan and 6.4 % in Myanmar, with a range of about 1–16 % in each.
- **Most of Afghanistan falls into class 2:** 73 % of pixels with all months (18 % class 1, 9 % class 3, 1 pixel class 4).
- **The DPI cannot tell the two countries apart.** With the same classes and population weighting, Myanmar may score as high as or higher than Afghanistan. That is despite Afghanistan getting about 320–340 mm of precipitation a year, against about 2,050 mm in Myanmar.

The reason is that SPEI measures anomalies against each pixel's own climate (is it drier than usual?), not how much water there is. A desert in a normal year scores the same as a rainforest in a normal year. Details are in [Drought definition - anomaly vs aridity](documentation/research/Drought%20definition%20-%20anomaly%20vs%20aridity.md).

### Open questions

1. **Add an aridity index as a second hazard dimension?**
   - Data: e.g. the Global Aridity Index v3 (precipitation / potential evapotranspiration, about 1 km, global).
   - Combination: a matrix of S_event class × aridity class, or an aridity weight in the DPI.
   - This matters most if the Afghanistan and Myanmar results are compared with each other.
2. **Check against vegetation health?**
   - **FAO ASI recalculated for ADM2:** the Agricultural Stress Index (share of cropland with Vegetation Health Index below 35) per district, from the FAO pixel data. It measures actual crop stress, including irrigation shortfalls, and is the basis of INFORM's drought component. A GEE script from Myanmar exists.
   - **Combined Drought Indicator (CDI):** combines precipitation, soil moisture and vegetation greenness. It is impact-aware but only goes back to about 2012–2015.
   - Either can confirm whether the SPEI-6 districts and drought years match observed vegetation stress.
3. **Season filter:** count all months (Myanmar method), or only Mar–Jun end months (growing and pasture season)? See the explanation below and the [step 04 note](documentation/WIP_documentation/04_drought_recurrence_event_share.md).

### Why filter by SPEI-6 end month

Each monthly SPEI-6 value describes the water balance of the **6 months up to and including that month**. The value for June covers January–June, the value for September covers April–September. Filtering by end month therefore selects which 6-month windows are counted, not which months it rained in.

| End months | Windows covered    | What they describe                                                                                                                                                                                        |
|------------|--------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Mar–Jun    | Oct–Mar to Jan–Jun | Winter and spring precipitation (most of Afghanistan's rain and snow falls Oct–May). This decides the rainfed wheat harvest (Apr–Jul) and spring pasture growth.                                          |
| Jul–Nov    | Feb–Jul to Jun–Nov | Mostly near-rainless summer months. The anomaly is driven mainly by heat and evaporation and by tiny absolute differences in rain. Summer crops are irrigated with snowmelt, which SPEI does not capture. |
| Dec–Feb    | Jul–Dec to Sep–Feb | Autumn sowing conditions and early snowpack (optional sensitivity run, Dec–Jun).                                                                                                                          |

**Herding is still covered.** Dry months matter for herders: fodder shortages show up in Jul–Sep of drought years. But they are caused by poor pasture growth in Mar–Jun, which the windows ending in May and June measure. A window ending in September mostly measures summer heat in months without rain.

**Events are not cut by the filter.** Drought events are still detected on the full monthly series, so a drought that starts in winter and lasts into summer stays one event with its full length. The filter only decides which months count towards the shares.

The crop and pasture calendar behind this (mainly FEWS NET, FAO GIEWS, AAN) is in the [step 04 note](documentation/WIP_documentation/04_drought_recurrence_event_share.md). The exception is the east (Nangarhar, Kunar, Khost), which gets monsoon rain in Jul–Aug.

## Setup

Requires Python 3.13. Create a virtual environment **outside** any cloud-synced folder (e.g. iCloud), then install the pinned dependencies:

```powershell
py -3.13 -m venv C:\Users\<you>\.venvs\afg-drought
C:\Users\<you>\.venvs\afg-drought\Scripts\Activate.ps1
pip install -r requirements.txt
```

- `requirements.txt`: direct dependencies, pinned.
- `requirements-lock.txt`: full environment from `pip freeze`, for an exact rebuild (`pip install -r requirements-lock.txt`).

## Data

Input data is not tracked in git. See [data/README.md](data/README.md).

| Input                                   | Path                                                                                                                                                           |
|-----------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|
| GDO SPEI-6, 360 global monthly GeoTIFFs | `data/input/SPEI-6/` (deleted after clipping; re-download from the [GDO portal](https://drought.emergency.copernicus.eu/tumbo/gdo/download/) to rerun step 01) |
| GMID SPEI-3 and SPEI-6 (best-fit, 0.1°, monthly, 1995–2024), Afghanistan bbox subsets | `data/input/GMID/bestfit/SPEI-03/`, `.../SPEI-06/` (downloaded from [CEDA](https://data.ceda.ac.uk/eidc/deposits01/f5ce92b0-03e8-4719-82ff-c62e6ebe927b) by step 00) |
| Global Aridity Index v3.1 (annual), Afghanistan bbox | `data/input/aridity/ai_v31_yr_AFG.tif` (step 00b, from [figshare](https://doi.org/10.6084/m9.figshare.7504448)) |
| OCHA COD-AB admin boundaries (v04)      | `data/input/admin_boundaries/afg_admin_boundaries.shp/`                                                                                                        |
| Population grid                         | `data/input/population/` (to add)                                                                                                                              |

## Workflow

Run the scripts in order from the project root with the virtual environment active. Every script has `--help`.

| Step | Script                                                                               | What it does                                                                                           | Main outputs                                                                      | Notes                                                                            |
|------|--------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| 00   | [00_download_gmid_spei.py](scripts/00_download_gmid_spei.py)                         | Downloads GMID monthly SPEI (best-fit; SPEI-3 and SPEI-6, 1995–2024), checks MD5, keeps the Afghanistan bbox | `data/input/GMID/<version>/SPEI-NN/`, `download_log.csv`                          | GMID chain (SPEI-3 analysis in [scripts/SPEI-3/](scripts/SPEI-3/)); ~2 min per year file per connection |
| 00b  | [00b_download_aridity_index.py](scripts/00b_download_aridity_index.py)               | Downloads the Global Aridity Index v3.1 (annual, ~1 km) and keeps the Afghanistan bbox                 | `data/input/aridity/ai_v31_yr_AFG.tif`                                            | Used only for the GMID QA check; no aridity mask in the analysis                 |
| SPEI-3 / 01 | [SPEI-3/01_clip_spei3_gmid.py](scripts/SPEI-3/01_clip_spei3_gmid.py)          | Clips GMID best-fit SPEI-3 (1995–2024) to Afghanistan; −inf → −2.88, +inf → +2.88, all logged. `--scale 6` does the same for GMID SPEI-6 | `data/interim/SPEI-3_GMID_AFG_clipped/`, `data/interim/SPEI-6_GMID_AFG_clipped/`                                           | [WIP note](documentation/WIP_documentation/SPEI-3_01_clip_spei3_gmid.md)         |
| SPEI-3 / 02 | [SPEI-3/02_drought_month_share.py](scripts/SPEI-3/02_drought_month_share.py)  | Drought-month share (SPEI ≤ −1.5, single months, no event rule): map, share per year with reported droughts, share by end month. `--season wet` (windows inside Oct–May) or `all`; `--scale 6` for SPEI-6 | `data/interim/SPEI-<3/6>_indicators/<label>/`, `results/figures/GMID/SPEI-<3/6>/` | [Note](documentation/WIP_documentation/GMID_drought_month_share.md): main runs SPEI-3 wet and SPEI-6 all |
| SPEI-3 / 03 | [SPEI-3/03_qgis_print_layout.py](scripts/SPEI-3/03_qgis_print_layout.py) | Styles the GMID layers in the QGIS project (Turbo, shared 0–20 % scale; highlighted provinces Daykundi and Samangan) and builds the A4 print layout. Run with `C:\OSGeo4W\bin\python-qgis-ltr.bat`, QGIS closed | `afghanistan_drought_exposure.qgz` (layout "GMID drought-month share (A4)"), `qgis_layouts/GMID_drought_month_share_A4.qpt`, `results/figures/GMID/GMID_drought_month_share_A4.pdf/.png` | Writes a timestamped project backup first |
| 01   | [01_clip_spei6_gdo.py](scripts/01_clip_spei6_gdo.py)                                 | Clips the global SPEI-6 rasters to Afghanistan; sets −inf cells to −3.0 and logs them                  | `data/interim/SPEI-6_AFG_clipped/`                                                | [WIP note](documentation/WIP_documentation/01_clip_spei6_gdo.md)                 |
| 02   | [02_qa_valid_month_count.py](scripts/02_qa_valid_month_count.py)                     | QA: valid months per pixel (does GDO mask desert pixels?)                                              | `data/interim/qa/`, `results/figures/qa/`                                         | All 1,126 pixels valid in all 360 months                                         |
| 03   | [03_qa_spei_above_threshold.py](scripts/03_qa_spei_above_threshold.py)               | QA: mask of pixels with SPEI-6 > 3 (unstable fitting in deserts?)                                      | `data/interim/qa/`, `results/figures/qa/`                                         | 20 pixels in 5 months (2022, 2024), not in the deserts                           |
| 04   | [04_drought_recurrence_event_share.py](scripts/04_drought_recurrence_event_share.py) | S_event, recurrence (S_month), event count, longest event; optional season filter (`--end-months 3-6`) | `data/interim/drought_indicators/<label>/`, `results/figures/drought_indicators/` | [WIP note](documentation/WIP_documentation/04_drought_recurrence_event_share.md) |
| 05   | (planned) ADM2 aggregation                                                           | DPI, population per class, population-weighted S_event, pixel count per district                       |                                                                                   | Needs the population grid                                                        |

Examples:

```powershell
python scripts/00_download_gmid_spei.py                                # GMID best-fit SPEI-3 + SPEI-6, 1995–2024
python scripts/01_clip_spei6_gdo.py
python scripts/02_qa_valid_month_count.py
python scripts/03_qa_spei_above_threshold.py --threshold 3
python scripts/04_drought_recurrence_event_share.py                    # all months
python scripts/04_drought_recurrence_event_share.py --end-months 3-6   # Mar–Jun end months (proposed main run)
python scripts/SPEI-3/01_clip_spei3_gmid.py                           # GMID SPEI-3
python scripts/SPEI-3/02_drought_month_share.py --season wet          # GMID SPEI-3, wet season
python scripts/SPEI-3/01_clip_spei3_gmid.py --scale 6                 # GMID SPEI-6
python scripts/SPEI-3/02_drought_month_share.py --scale 6 --season all  # GMID SPEI-6, all months
```

## Documentation

**Method notes** in [documentation/research/](documentation/research/):

| Note                                                                                                                                                                                                                                                                                                                            | Content                                                                       |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------|
| [Predocumentation_Afghanistan_drought](documentation/research/Predocumentation_Afghanistan_drought.md)                                                                                                                                                                                                                          | Planned method, indicators, Afghanistan-specific issues, validation plan      |
| [Afghanistan Drought Exposure Index Feasibility Review](documentation/research/Afghanistan%20Drought%20Exposure%20Index%20Feasibility%20Review.md)                                                                                                                                                                              | Dataset comparison (GDO, GMID, ERA5-Drought, CHIRPS, ASI)                     |
| [Exposure calculation research](documentation/research/Exposure%20calculation%20research.md)                                                                                                                                                                                                                                    | Population exposure (DPI), class problem, planned script 05                   |
| [Drought definition - anomaly vs aridity](documentation/research/Drought%20definition%20-%20anomaly%20vs%20aridity.md)                                                                                                                                                                                                          | Why SPEI ignores absolute water amounts; aridity as a second hazard dimension |
| [Afghanistan drought hazard](documentation/research/Afghanistan%20drought%20hazard.md), [Claudes CDI and alternatives comparison](documentation/research/Claudes%20CDI%20and%20alternatives%20comparison.md), [Dataset review approach](documentation/research/Dataset%20review%20approach%20-%20HeiGIT%20Risk%20Assessment.md) | Project overview, CDI comparison, general dataset review approach             |

**Step notes** in [documentation/WIP_documentation/](documentation/WIP_documentation/): one note per processing step, with inputs, outputs, decisions and results.

## Open decisions

- Season filter for the main run: all months or Mar–Jun end months
- Population dataset and year (same as Myanmar); total and/or rural population
- Exposure classes: keep the Myanmar classes (0–5–10–15 %) and add the population-weighted mean S_event
- Aridity as a second hazard dimension, and whether results will be compared with Myanmar
- GMID as a cross-check for GDO

## Structure

```
data/
  input/                    raw source data (git-ignored)
  interim/                  clipped rasters, QA and indicator rasters (git-ignored)
scripts/                    processing scripts, numbered by step (01–04: GDO SPEI-6)
  figure_style.py           shared figure functions for the GMID scripts (same class bins in all maps)
  SPEI-3/                   GMID analysis: SPEI-3 seasons and SPEI-6 all months (single drought months)
  old_myanmar_scripts/      Myanmar scripts the workflow is adapted from
results/figures/            QA and indicator maps
documentation/
  research/                 method notes and research
  WIP_documentation/        notes per processing step
```
