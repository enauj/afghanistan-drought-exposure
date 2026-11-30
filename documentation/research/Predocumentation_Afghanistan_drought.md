---
tags:
  - drought
  - HeiGIT
  - GIS
  - Humanitarian
Course / Topic: Afghanistan Risk Assessment
Project: HeiGIT
---
# Afghanistan Risk Assessment: Drought Hazard Indicator (SPEI-6) – Pre-documentation

30 Nov 2026 · @Elias Naujoks · Draft

## Background and purpose

The drought hazard layer for the Afghanistan risk assessment is the frequency of persistent severe agricultural drought: months that fall inside an event of at least 3 consecutive months with SPEI-6 ≤ −1.5, over 1996–2025.

This replaces the Myanmar documentation, which described SPEI-12 and single-month thresholds. The Myanmar analysis was later switched to SPEI-6 and an event-based definition. This document records that updated method and adapts it to Afghanistan.

Changes from the Myanmar documentation:

- **Index:** SPEI-12 → SPEI-6. A 6-month window matches a growing season, so it tracks agricultural rather than hydrological drought.
- **Drought definition:** single months below a threshold → events of at least 3 consecutive months with SPEI-6 ≤ −1.5. This drops short dips that do not hurt crops.
- **Main indicator:** share of drought months → share of months inside qualifying events. Plain recurrence (share of months ≤ −1.5) stays as a supporting indicator.
- **New outputs:** event count, maximum event duration, monthly binary drought masks, and national and ADM2 event tables.

## Data sources

All hazard indicators come from one dataset: monthly GDO SPEI-6 at 0.25°, for the same 360 months used for Myanmar (Jan 1996 – Dec 2025).

|   |   |   |   |
|---|---|---|---|
|Dataset|Use|Details|Status|
|[GDO SPEI-6 (ERA5), v1.0.0](https://data.jrc.ec.europa.eu/dataset/4ce50544-d434-4897-92ab-a9b720e1a052)|Hazard (all indicators)|Monthly, 0.25° (~28 × 23 km at 34°N), EPSG:4326, ERA5 precipitation and temperature. Download from the [GDO download portal](https://drought.emergency.copernicus.eu/tumbo/gdo/download/). CC BY 4.0, © European Union.|Global files already downloaded for Myanmar (`SPEI-6_global`)|
|Afghanistan admin boundaries (ADM0, ADM1, ADM2)|Clipping and aggregation|Needs `adm2_pcode` and `adm2_name`|To source (OCHA COD-AB via HDX)|
|Population grid|Exposure weighting|Same product and year as the Myanmar run|To confirm|
|Cropland layer, ideally rainfed vs. irrigated|Agricultural exposure weighting (optional)|Separates rainfed (_lalmi_) from irrigated land|To decide|
|FAO ASIS Agricultural Stress Index (ASI)|Validation|GAUL2 dekadal series, via the existing GEE script|Script exists, Afghanistan run pending|

The GDO factsheets give 1991–2020 as the baseline for the ERA5-based indices. Confirm that this applies to SPEI-6, and check how GDO treats very dry pixels, in the [SPEI factsheet](https://drought.emergency.copernicus.eu/data/factsheets/factsheet_spei.pdf) before finalising.

## Hazard indicators

The main hazard indicator is the event-month share. The share of months ≤ −1.5 and the drought masks support it and help explain it.

**Definitions, per pixel and month t**

- _Valid month:_ the SPEI-6 value is finite and not nodata.
- _Drought month:_ SPEI-6(t) ≤ −1.5, which is severe drought or worse.
- _Drought event:_ a run of at least 3 consecutive drought months. A non-drought month or a missing month ends the run. A run that is still going in Dec 2025 counts as an event.

**1. Event-month share (main indicator)**

```latex
S_{event} = \frac{\text{number of months belonging to qualifying drought events}}{\text{number of valid months}}
```

This is the share of time a pixel spent in persistent severe drought. Isolated dips of 1 or 2 months are left out. For Myanmar this ranged from 1% to 16% per pixel, with a mean of 6.4%.

**2. Share of months ≤ −1.5 (supporting indicator)**

```latex
S_{month} = \frac{\text{number of months with SPEI-6} \le -1.5}{\text{number of valid months}}
```

SPEI is standardised against a baseline, so about 6.7% of months fall at or below −1.5 everywhere during that baseline. Differences between pixels therefore show where 1996–2025 was drier than the baseline. They do not show where it is more arid. Use this indicator as context, not as the hazard score.

**3. Event descriptors (supporting)**

Three further rasters: the number of events, the total months in events, and the longest event in months. Use them to tell many short events apart from a few long ones.

**4. Drought masks**

- _Monthly binary masks_ (1 = drought month, 0 = no drought, 255 = nodata). These feed the national and ADM2 event tables.
- _Static drought-prone mask_ (optional). This marks pixels whose S_event is above a set threshold, for maps and overlays. The threshold is still open; see Open decisions.

## Processing workflow

The Myanmar scripts can be reused with few changes. The main edits are swapping the hard-coded `MMR` paths and suffixes for an ISO3 parameter (`AFG`), and using the Afghanistan boundaries.

1. **Clip** the global SPEI-6 GeoTIFFs to the Afghanistan ADM0 boundary (`clip_spei-6_mmr.py` → `clip_spei-6_afg.py`). Output: `SPEI-6_afghanistan_clipped/`.
2. **Run QA on the stack.** Check there are 360 months with no gaps (built into the scripts). Write a valid-month-count raster and map any pixels GDO masks, expected in the south-west deserts.
3. **Build monthly drought masks** with `SPEI-6_drought_mask_calculation.py`, threshold −1.5.
4. **Compute recurrence**, meaning S_month and the valid-month count, with `spei-6_recurrence.py`.
5. **Detect events** with `SPEI-6_persistent_drought_events.py`, threshold −1.5, minimum 3 months. Outputs: event count, event-month count and maximum duration.
6. **Compute S_event** as event-month count divided by valid-month count. In the Myanmar folder this raster exists, but the script that made it does not. Add the calculation to step 5 so it can be reproduced.
7. **Build event tables** (`national_event_table.py`, `adm2_event_table.py`) to list historical events with their dates, extent and affected districts.
8. **Aggregate to admin units** and weight by exposure; see the next section.
9. **Run sensitivity checks and validation**; see Afghanistan-specific considerations and the Validation plan.

## Aggregation to administrative units

S_event is summarised per ADM2 district with the same three statistics used for Myanmar, plus an exposure-weighted mean. In Afghanistan, though, many districts are smaller than one SPEI pixel, so the zonal method needs to change.

|   |   |   |
|---|---|---|
|Statistic|Meaning|Afghanistan note|
|Mean S_event|Typical persistent-drought frequency in the district|Weight each pixel by the fraction of it inside the district (e.g. `exactextract`), not by whether its centroid falls inside|
|P90 S_event|Hotspots inside the district|Only meaningful when the district covers about 4 or more pixels|
|Area share of high-hazard pixels|How much of the district is drought-prone|Same caveat as P90. The high-hazard threshold is still open.|
|Exposure-weighted mean S_event|Hazard as experienced by people, or by cropland|Myanmar weighted by population. For Afghanistan, also weight by rainfed cropland.|

One SPEI pixel is about 640 km² at 34°N. Afghanistan has about 400 districts over roughly 650,000 km², so an average district covers only about 2–3 pixels. Districts in the east, around Kabul, are smaller still. For each district, add a QA column with the number of pixels it covers, as a fractional count. If ADM2 results look too coarse, report at ADM1 (34 provinces) as well.

## Afghanistan-specific considerations and limitations

The method can be defended for Afghanistan if it is framed as the _relative frequency of persistent severe climatic water deficits_. It is not a measure of absolute aridity or water availability. It also needs the checks below.

|   |   |   |
|---|---|---|
|Issue|Why it matters in Afghanistan|Mitigation|
|Dry-season standardisation|Most rain and snow falls Nov–May, and Jun–Oct is close to rainless in most areas. A SPEI-6 ending Jul–Oct covers mainly dry months, where tiny absolute deficits become large standardised anomalies.|Sensitivity run counting only SPEI-6 values that end in growing-season months (e.g. Mar–Jun for winter wheat). Compare district rankings with the all-months run.|
|Hyper-arid deserts (Registan, Dasht-e Margo)|Fitting a distribution to near-zero water balance is unstable, and GDO may mask these pixels.|Map the valid-month count. Flag or exclude pixels with fewer than 300 valid months. Report how much of each district is masked.|
|Snowmelt-fed irrigation|Irrigated valleys depend on upstream snowpack and river flow. SPEI-6 is a local climatic balance and does not track snow storage or upstream supply.|State that the indicator mainly represents rainfed agricultural drought. Weight exposure by rainfed cropland. Optionally add SPEI-12 as a hydrological complement.|
|ERA5 in complex terrain|0.25° smooths the Hindu Kush valleys, and ERA5 precipitation is uncertain in mountains. Standardisation removes the mean bias but not errors in variability.|Validate against the ASI and documented drought years. Treat values in narrow-valley districts with care.|
|Overlapping windows|Consecutive SPEI-6 values share 5 of their 6 months. So a 3-month event is one sustained deficit over about 8 months, not 3 independent dry months.|Describe events as single drought episodes, not separate shocks.|
|Warming trend|Rising temperature pushes evapotranspiration up and SPEI down over time. As a result, recent droughts weigh more heavily in the indicator.|Report events by decade in the national event table. Note that this is historical, not projected, hazard.|
|Threshold choice|−1.5 is strict, so events are rare, and in some districts the result may rest on only 1 or 2 episodes.|Keep a sensitivity run at −1.0 (the scripts support it). Report event counts alongside the shares.|

## Validation plan

The indicator is accepted if the national event table picks up Afghanistan's documented major droughts and the district pattern broadly matches the ASI.

- **Temporal check.** Compare the dates in the national event table with documented drought years. Candidate years from the literature, to be confirmed with sources: 1999–2001, 2006, 2008, 2011, 2018 and 2021–2022. A known drought that is missed, or a large event with no documented impact, needs an explanation.
- **ASI cross-check.** Run the existing GEE script (`FAO_ASI_GAUL_drought_event_identification.py`) for Afghanistan. Compare its district events with the SPEI-6 events. The ASI is based on vegetation and covers cropland only, so it is an independent check of agricultural impact.
- **Seasonal sensitivity.** Compare district rankings from the all-months run and the growing-season run with a Spearman rank correlation. If the rankings differ a lot, use the growing-season version.
- **Threshold sensitivity.** Compare district rankings at −1.5 and −1.0.
- **Literature cross-check.** Check whether the regional pattern matches published Afghanistan drought studies, for example [Qutbudin et al. 2019](https://mdpi.com/2073-4441/11/5/1096) and the [sub-catchment SPEI study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9901756/).

## Outputs and parameters

|   |   |
|---|---|
|Parameter|Value|
|Index|GDO SPEI-6 (ERA5), monthly, 0.25°|
|Period|Jan 1996 – Dec 2025 (360 months)|
|Drought month threshold|SPEI-6 ≤ −1.5 (sensitivity run: −1.0)|
|Minimum event length|3 consecutive months|
|Missing month|Ends the current run|
|Minimum valid months per pixel|To set (proposed: 300)|
|High-hazard threshold for area share|To set|

|   |   |   |
|---|---|---|
|Output|Type|Content|
|`SPEI-6_below_-1.5_min_3_months_event_month_share.tif`|Raster, float 0–1|S_event, the main indicator|
|`SPEI-6_below_-1.5_recurrence_rate_percent.tif`|Raster, %|S_month|
|`..._event_count.tif`, `..._event_month_count.tif`, `..._max_event_duration_months.tif`|Raster, uint16|Event descriptors|
|`..._valid_month_count.tif`|Raster, uint16|QA|
|`drought_mask_SPEI-6_below_-1.5_YYYYMMDD.tif`|360 rasters, uint8|Monthly drought masks|
|`national_..._event_table.csv`, `ADM2_..._event_table.csv`|Tables|Historical drought events|
|`adm2_drought_exposure_afg.gpkg` and `.csv`|Vector and table|Mean, P90, area share, exposure-weighted mean, pixel count per district|

## Open decisions

- Main run: all months, or growing-season end months only (decide after the seasonal sensitivity check)
- Threshold for the high-hazard area share and the static drought-prone mask. Options: a fixed share (e.g. 10%) or a national percentile (e.g. P75 of S_event).
- Exposure weighting: population only, or population plus rainfed cropland. Which cropland layer?
- Reporting level: ADM2 only, or ADM2 plus ADM1 for small districts
- Whether to add SPEI-12 as a hydrological complement for irrigated areas
- Population dataset and year, to match the Myanmar run

## Sources

- [GDO SPEI-6 dataset record (JRC)](https://data.jrc.ec.europa.eu/dataset/4ce50544-d434-4897-92ab-a9b720e1a052)
- [GDO data download portal](https://drought.emergency.copernicus.eu/tumbo/gdo/download/)
- [ERA5–Drought documentation (ECMWF)](https://confluence.ecmwf.int/x/CjAbHg)
- [Qutbudin et al. 2019, Seasonal drought pattern changes in Afghanistan](https://mdpi.com/2073-4441/11/5/1096)
- [Sub-catchment meteorological drought in Afghanistan (SPEI, station data)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9901756/)
- Myanmar Risk Assessment: Drought Indicator Calculation (internal, outdated SPEI-12 version)

# Afghanistan drought hazard – method notes (2026-11-30)

Pre-documentation doc: [https://claude.ai/artifact/Wjn8QmSguYgpwykMAX3uoC](https://claude.ai/artifact/Wjn8QmSguYgpwykMAX3uoC)

## Method (carried over from the updated Myanmar run)

- GDO SPEI-6 (ERA5, 0.25°, monthly), Jan 1996 – Dec 2025 (360 months)
- Drought month: SPEI-6 ≤ −1.5. Drought event: at least 3 consecutive drought months; a missing month ends the run.
- Main indicator: event-month share (months inside events / valid months). For Myanmar this was 1–16% per pixel, mean 6.4%.
- Supporting: share of months ≤ −1.5, event count, longest event, monthly binary masks, optional static drought-prone mask.
- Scripts are in Update_drought_SPEI-6/scripts and scripts_SPEI_drought_event_identification. Swap the hard-coded MMR for AFG. The step that computes event-month share is not in a script yet.

## Viability verdict

Defensible as "relative frequency of persistent severe climatic water deficits", provided these checks are done:

1. Dry-season standardisation (Jun–Oct is near-rainless): run a sensitivity case that counts only growing-season end months (Mar–Jun).
2. Hyper-arid SW deserts: check the valid-month count and flag or exclude masked pixels.
3. Snowmelt-fed irrigation is not captured: frame the indicator as rainfed agricultural drought and weight by rainfed cropland; SPEI-12 is an optional complement.
4. Small districts relative to the ~640 km² pixel: use fractional-coverage zonal statistics, add a pixel-count QA column, and consider reporting at ADM1.
5. Validate against documented drought years and FAO ASI (GEE script exists).

## Open decisions

All-months vs growing-season main run; high-hazard threshold; exposure weights; ADM level; SPEI-12 complement; population dataset.