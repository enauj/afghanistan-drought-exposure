---
tags:
  - HeiGIT
  - drought
  - GIS
  - geodata
  - Humanitarian
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# Afghanistan Drought Exposure: Index Feasibility Review

30 Nov 2026 · @Elias Naujoks
## Recommendation

Use GMID SPEI-6 as the main hazard index for the Afghanistan drought exposure: the best-fit-distribution version, 0.1°, 1995–2024. Pair it with a FAO ASI recomputed per ADM2 as an impact-based second indicator. Keep GDO SPEI-6 as a cross-check and as the bridge to the Myanmar run.

|   |   |   |
|---|---|---|
|Role|Dataset|Why|
|Main hazard indicator|GMID SPEI-6, best-fit version|Finer grid, better precipitation input in data-sparse mountains, more robust in arid areas|
|Impact indicator|FAO ASI recomputed per ADM2 from pixel-level weighted VHI|Shows actual crop stress, including irrigation shortfalls|
|Cross-check and Myanmar comparability|GDO SPEI-6 (ERA5)|Same method as Myanmar, operational through 2025|
|Validation of recent events|Combined Drought Indicator (CDI), documented drought years|Short record (2012/2015 onward) but impact-aware|

If time is short, stay with GDO SPEI-6 and run the sensitivity checks in the pre-documentation (seasonal filter, desert masking, threshold).

## What Afghanistan's hydroclimate demands

A suitable index has to cope with five conditions:

- **Arid to hyper-arid climate.** Rainfall is low and highly variable, and parts of the south-west receive almost none. A single fixed probability distribution fits poorly there, so the standardised index becomes unstable.
- **Strong seasonality.** Most precipitation falls Nov–May, and Jun–Oct is close to rainless. In dry months, tiny absolute deficits turn into large standardised anomalies.
- **Snowmelt-fed irrigation.** Irrigated valleys depend on snowpack and river flow from the Hindu Kush. An index that measures only the local water balance misses this supply.
- **High evaporative demand and a warming trend.** This favours indices that include evapotranspiration (SPEI) over rainfall-only ones (SPI).
- **Sparse observations in complex terrain.** Few rain gauges are reported, so precipitation inputs that merge gauge, satellite and reanalysis data are more reliable than reanalysis alone.

Small districts add a further constraint: about 400 ADM2 units over roughly 650,000 km². Coarse grids leave most districts with only a few pixels.

## Candidate datasets compared

I found no study comparing GDO and GMID directly for Afghanistan. The ranking below rests on each dataset's inputs, resolution and method.

|   |   |   |   |
|---|---|---|---|
|Dataset|Resolution and period|Strengths for Afghanistan|Weaknesses|
|[GMID](https://nora.nerc.ac.uk/id/eprint/542604/) SPEI and SPI|0.1°, 1980–2024, weekly and monthly|Precipitation from MSWEP, which merges gauges, satellite and reanalysis. Best-fit distribution per pixel, so more robust in arid areas. About 15–20 pixels per district. Also offers EDDI, SEDI and SVPDI.|Ends in 2024, so misses the 2025 northern drought. New dataset with little track record. Not the source used for Myanmar.|
|[GDO SPEI-6](https://data.jrc.ec.europa.eu/dataset/4ce50544-d434-4897-92ab-a9b720e1a052) (Copernicus, ERA5)|0.25°, monthly, operational through 2025|Same source as Myanmar. Operationally maintained.|ERA5 precipitation is uncertain in steep terrain. Uses a single distribution. Only about 2–3 pixels per district.|
|[ERA5–Drought](https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly) SPEI (Copernicus Climate Data Store)|0.25°, 1940 to present, 1991–2020 baseline|Long record. Ensemble spread gives an uncertainty estimate.|Same ERA5 weaknesses as GDO.|
|CHIRPS SPI|0.05°, 1981 to present|Fine grid. Used by humanitarian actors in Afghanistan (ICCT, Protection Cluster).|Rainfall only, no evapotranspiration. Weak where precipitation falls as snow.|
|Vegetation indices: VCI, VHI, [ASI](https://www.fao.org/giews/earthobservation/faq.jsp)|1 km, 1984 to present|Shows actual crop response, including irrigation shortfalls. One study of northern Afghanistan found VCI the best long-term drought tracker.|Measures impact rather than climatic hazard. Also affected by non-drought factors such as conflict and fallowing.|
|Snow and land-surface models: FLDAS, snow-cover anomalies|Varies|The only option that captures snowmelt supply to irrigated valleys.|Extra processing. Better suited as a separate hydrological layer.|

## What GMID is

GMID (Global Multi-Index Drought) is a global gridded dataset of five standardised drought indices. It was published in 2026 by Noguera, Bulut, Chevuturi, Barker and Hannaford at the UK Centre for Ecology & Hydrology, with a paper in _Scientific Data_.

- **Indices:** SPI (rainfall), SPEI (rainfall minus potential evapotranspiration), EDDI (evaporative demand), SEDI (evapotranspiration deficit) and SVPDI (vapour pressure deficit).
- **Time scales:** 1–12, 18, 24 and 48 months, as weekly and monthly series.
- **Grid and period:** 0.1° (about 9–11 km), global, 1980–2024.
- **Inputs:** precipitation from MSWEP v2.8, which merges gauges, satellite and reanalysis; evaporation from GLEAM v4.2a; other meteorology from MSWX.
- **Two versions:** a _reference_ version using the conventional distribution per index (e.g. log-logistic for SPEI), and a _flexible_ version that picks the best-fitting distribution for each case. The flexible version matters most in arid regions, where the standard distribution fits poorly.
- **Access:** via the NERC Environmental Information Data Centre, DOI [10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b](https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b). Cite the dataset when reusing. Its licence still needs confirming.

## Using FAO ASI at ADM2

The GAUL-to-ADM2 mismatch can be avoided by building ASI from FAO's pixel-level rasters instead of the per-GAUL tables. All ASIS layers are available as global 1 km rasters from 1984 onwards, through the [FAO Agro-informatics Platform](https://eo.apps.fao.org/access.jsp) and Google Earth Engine (access on request from FAO).

1. **Recompute ASI per ADM2 (preferred).** FAO defines ASI as the share of cropland pixels with weighted mean VHI below 0.35 over the season. Take the pixel-level weighted mean VHI raster, apply a crop mask, and calculate that share for each ADM2. The existing GEE event logic (ASI above 30% for at least 9 dekads) then runs on ADM2 unchanged.
2. **Historic Agricultural Drought Frequency raster (1984–2025).** A ready-made frequency layer that could be aggregated directly. First check in its metadata whether it is computed per pixel or is the GAUL-level ASI rasterised. If the latter, it has the same unit problem.
3. **Fallback: cropland-weighted crosswalk.** Because ASI is a share of cropland, intersect the GAUL2 and ADM2 boundaries and weight by the cropland area in each piece:

```latex
ASI_{ADM2} = \frac{\sum_{g} ASI_g \times A^{crop}_{g \cap ADM2}}{\sum_{g} A^{crop}_{g \cap ADM2}}
```

This assumes stress is spread evenly within each GAUL unit. Document that assumption, and report how much of each ADM2 comes from split GAUL units.

## Role of the Combined Drought Indicator (CDI)

CDI suits validation of recent events, not hazard frequency. It is produced by the Copernicus European and Global Drought Observatories (JRC), and OCHA redistributes an Afghanistan subset on [HDX](https://geo.btaa.org/catalog/6e8f30fd-2929-46e3-b77a-674fce19e218) covering 2015 to Sept 2025.

- **Strength:** CDI combines SPI, soil moisture and fAPAR (vegetation greenness) into watch, warning, alert and recovery classes. An alert means vegetation has actually responded, which is closer to agricultural impact.
- **Limits:** about 10–13 years of data, dominated by the 2018 and 2021–2023 droughts. That is too few episodes for a stable frequency per district. The classes are tuned for real-time monitoring, and the method has changed across versions.
- **Use:** check whether districts with high SPEI-6 event share also had CDI warning or alert status during 2018 and 2021–2023.

## Open checks

- Confirm GMID's licence and download format, and test one month over Afghanistan
- Compare GMID and GDO SPEI-6 event shares for the overlap 1996–2024. Rank districts with each and correlate the rankings.
- Request GEE access to the ASIS assets, or download the weighted mean VHI rasters from the FAO Agro-informatics Platform
- Check whether the Historic Agricultural Drought Frequency raster is computed per pixel or from GAUL-level ASI
- Decide whether to rerun Myanmar with GMID so both countries share one method

## Sources

- [Noguera et al. 2026, GMID, Scientific Data (NORA record)](https://nora.nerc.ac.uk/id/eprint/542604/)
- [GMID dataset record (data.gov.uk / EIDC)](https://www.data.gov.uk/dataset/high-resolution-global-multi-index-drought-gmid-dataset-1980-2024)
- [GDO SPEI-6 dataset record (JRC)](https://data.jrc.ec.europa.eu/dataset/4ce50544-d434-4897-92ab-a9b720e1a052)
- [ERA5–Drought (Copernicus Climate Data Store)](https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly)
- [FAO ASIS data access](https://eo.apps.fao.org/access.jsp)
- [FAO ASIS FAQ (ASI definition)](https://www.fao.org/giews/earthobservation/faq.jsp)
- [FAO ASIS WMTS layers (incl. Historic Agricultural Drought Frequency)](https://www.fao.org/giews/earthobservation/open_WMS.jsp?dataset_id=HDF)
- [Afghanistan CDI on HDX (catalogue entry)](https://geo.btaa.org/catalog/6e8f30fd-2929-46e3-b77a-674fce19e218)
- [Protection Cluster technical note, CHIRPS SPI in Afghanistan, Oct 2025](https://globalprotectioncluster.org/sites/default/files/2026-07/Technical%20Note%20-%20Afghanistan%20%E2%80%93%20Integration%20of%20Drought%20%28SPI%29%20and%20Protection%20Risks%20Severity_v101025.pdf)
- [Nabizada et al., drought indices in Afghanistan's North Basin](https://avesis.erciyes.edu.tr/yayin/8f8facf3-25f5-4dd8-ad03-d456df615959/assessing-spatiotemporal-dynamics-of-meteorological-and-agricultural-drought-in-the-north-basin-of-afghanistan-using-multiple-remote-sensing-based-drought-indices)