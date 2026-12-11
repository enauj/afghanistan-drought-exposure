---
tags:
  - HeiGIT
  - drought
  - GIS
  - afghanistan
  - remote sensing
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# New satellite data and methods for drought hazard: what could we use?

11 Dec 2026 · @Elias Naujoks · Draft

## Question

Are there recent advances in estimating drought hazard from satellite data that we should use, or are we at the limit of current research?

## Short answer

The field is active, but for our product, a drought recurrence share over about 30 years, we are close to what the data allow. The limit is the length of the satellite records, not the index methods.

- **Only a few records reach 30 years or more:** precipitation and temperature products (ERA5, MSWEP, CHIRPS), AVHRR greenness, Landsat and ESA CCI soil moisture.
- **Most newer sensors start in 2000 or later:** SMAP, TROPOMI, GRACE and ECOSTRESS measure more directly or at higher resolution, but they cannot yet support frequencies over 30 years. They suit validation and recent years.
- **In Afghanistan the bottleneck is the precipitation input.** There are very few rain gauges and the terrain is steep, so data uncertainty matters more than the choice of index.

## Overview

| Advance | What it measures | Record | Relevance for this project |
|---|---|---|---|
| **Soil moisture from microwave satellites**: ESA CCI Soil Moisture (combined product), SMAP | Water in the soil: agricultural drought as a hazard, not as vegetation response | CCI since 1978, 0.25°. SMAP since 2015, 9 km | CCI is long enough for 30 years but as coarse as GDO SPEI, with gaps over snow, frozen soil and steep terrain. |
| **Land surface models driven by satellite inputs**: ERA5-Land, FLDAS | Soil moisture, snow water equivalent (SWE), runoff | FLDAS Central Asia: 1 km, daily, since Oct 2000. FLDAS global: 0.1°, monthly, since 1982 | **Most relevant.** FLDAS Central Asia was built for FEWS NET food security work in Afghanistan. Its SWE covers snowmelt, the largest blind spot of SPEI. |
| **Evaporation and thermal stress**: Evaporative Stress Index (ESI), FAO WaPOR v3, GLEAM v4 | Actual water use by vegetation; separates irrigated from rainfed land | WaPOR v3 since 2018 (300 m global, 100 m Africa and Near East) | Short record. The 100 m layer ends at 65°E, so it covers only western Afghanistan (Herat, Farah, Nimroz). |
| **Solar-induced chlorophyll fluorescence (SIF)**: TROPOMI, GOME-2, reconstructed products | Photosynthesis directly; reacts earlier than NDVI | GOME-2 since 2007, TROPOMI since 2018, reconstructions since 2000 | Current research focus for flash drought. Too short and too coarse for our frequency indicator. |
| **Terrestrial water storage**: GRACE / GRACE-FO | Change in total water storage, including groundwater | Since 2002 (gap 2017–2018), about 300 km | Captures the groundwater decline in Helmand and Kabul, but is far too coarse for districts. |
| **Higher-resolution greenness**: MODIS, Landsat, Sentinel-2 | Vegetation condition at true 1 km (MODIS), 30 m (Landsat), 10 m (Sentinel-2) | MODIS since 2000, Landsat since 1984, Sentinel-2 since 2015 | MODIS avoids the pre-2007 16 km problem of FAO's AVHRR VHI ([VHI caveats](D_VHI_caveats.md), point 3). Landsat could map rainfed and irrigated fields over time. |
| **Methods**: combined indices, machine learning, flash and compound hot-dry drought | Better detection and forecasting | n/a | Reviews from 2026 find no single best index; combining greenness, water and temperature signals beats any single one. ML models need impact data for training, which barely exists for Afghanistan. |

## Options for this project

Ordered from cheapest to most effort.

### 1. Compare SPI with SPEI from GMID (no new data)

- **Why:** the README found that every calendar month had more drought months in 1996–2025 than the 6.7 % expected. Part of this may come from warming rather than missing precipitation: SPEI subtracts evaporative demand, which rises with temperature. Studies disagree on how strongly this inflates drought trends, depending mainly on how evaporative demand is calculated (Sheffield et al. 2012; Vicente-Serrano et al. 2020).
- **How:** run step 04 on GMID SPI-6 as well as SPEI-6 and compare the shares per pixel. GMID also provides EDDI (evaporative demand only).
- **Result:** a precipitation-only share and the extra share added by evaporative demand. This shows whether the high drought share is a rainfall signal or a warming signal, which matters for how the results are explained to Welthungerhilfe.

### 2. Snow drought from FLDAS Central Asia

- **Why:** irrigated agriculture in Afghanistan depends heavily on snowmelt in spring and summer, which SPEI does not see (see the [step 04 note](../WIP_documentation/04_drought_recurrence_event_share.md) and the [seasonal calendar](C_afghanistan_seasonal_calendar.md)).
- **How:** compute SWE anomalies or percentiles per pixel for 1 March and 1 April, and the share of years with SWE below a threshold (e.g. below the 20th percentile), for water years 2001–2025. Map it to the river basins and the districts they feed.
- **Limitations:**
  - **Short record:** 25 years, not 30, so present it as a separate indicator rather than combining it with S_event.
  - **No snow data assimilated:** the Central Asia run uses no snow observations, because there are so few in the region. McNally et al. (2022) show that its snow cover tracks satellite snow cover well.
  - **Upstream vs downstream:** snow falls in the mountains, but the impact happens in the irrigated valleys downstream. Linking the two needs a basin or command-area mapping.

### 3. MODIS-based VHI instead of FAO's AVHRR VHI

- **Why:** FAO's VHI before March 2007 is 16 km data resampled to 1 km. MODIS NDVI and land surface temperature give a true 1 km series from 2000.
- **How:** in Earth Engine, compute VCI and TCI from MODIS NDVI and LST, combine them into VHI, and calculate the share of seasons below 35 for 2001–2025 with our own crop mask and season windows.
- **Limitations:** we lose 1996–2000, and all other [VHI caveats](D_VHI_caveats.md) still apply (impact rather than hazard, highlands, irrigation trend, opium ban).

### 4. ESA CCI soil moisture as a hazard-side agricultural indicator

- **Why:** it covers the full 1996–2025 period and measures soil water directly, independent of how crops respond.
- **Limitations:**
  - **Coarse:** 0.25°, about 2–3 pixels per district.
  - **Gaps:** often missing over snow, frozen soil and steep terrain, i.e. in the highlands in winter and spring.
  - **Only the top few centimetres:** root-zone soil moisture would come from a model such as ERA5-Land or FLDAS instead.
- **Verdict:** probably a cross-check, not a main indicator.

### Not recommended for now

- **SIF, GRACE, WaPOR, ECOSTRESS:** too short, too coarse, or incomplete over Afghanistan for a recurrence share. They are worth revisiting for monitoring recent events.
- **Machine-learning drought indices:** they need training data on impacts (e.g. crop yields per district), which barely exists for Afghanistan.

## Recommendation

1. Do option 1 first. It needs no new data, and it answers an open question from the current results.
2. Add option 2 as a separate snow drought indicator if the irrigated valleys matter for the risk assessment.
3. For the agricultural vegetation indicator, decide between FAO's AVHRR VHI (1996–2025, coarse before 2007) and MODIS VHI (2001–2025, true 1 km). Compare the two for the overlapping years.

## Open questions

- Which snow date or season window best predicts irrigated wheat in the major basins (Helmand, Kabul, Amu Darya tributaries)?
- How should upstream snow be linked to downstream districts: river basin, irrigation command area, or a simple distance rule?
- Can SPI, snow and vegetation indicators sit side by side in the exposure step, or do we need one combined hazard class?

## Sources

- McNally, A. et al. (2022). A Central Asia hydrologic monitoring dataset for food and water security applications in Afghanistan. *Earth System Science Data* 14, 3115–3135. https://doi.org/10.5194/essd-14-3115-2022
- [FLDAS Central Asia (NASA LDAS)](https://ldas.gsfc.nasa.gov/fldas/models/central-asia)
- [FLDAS2 Noah-MP Central Asia daily 0.01° (NASA Earthdata)](https://www.earthdata.nasa.gov/data/catalog/ges-disc-fldas-noahmp001-g-ca-d-001)
- [USGS FEWS NET snow water equivalent anomaly](https://earlywarning.usgs.gov/fews/product/188)
- [FAO WaPOR v3, actual evapotranspiration 100 m (catalogue, incl. bounding box)](https://data.apps.fao.org/catalog/iso/16ef37f6-7334-4563-9e01-239b0f8e1af8)
- [WaPOR v3 overview (eLEAF / ESA)](https://thermal2023.esa.int/iframe-agenda/files/presentation-163.pdf)
- Dorigo, W. et al. (2017). ESA CCI Soil Moisture for improved Earth system understanding: state-of-the-art and future directions. *Remote Sensing of Environment* 203, 185–215. https://doi.org/10.1016/j.rse.2017.07.001
- Sheffield, J., Wood, E. F. & Roderick, M. L. (2012). Little change in global drought over the past 60 years. *Nature* 491, 435–438. https://doi.org/10.1038/nature11575
- Vicente-Serrano, S. M. et al. (2020). Unraveling the influence of atmospheric evaporative demand on drought and its response to climate change. *WIREs Climate Change* 11, e632. https://doi.org/10.1002/wcc.632
- [Saba, Ahmadian & Dubovyk (2026). A review of remote sensing for agricultural drought. *GIScience & Remote Sensing* 63](https://www.tandfonline.com/doi/full/10.1080/15481603.2026.2738981)
- [Remote sensing and machine learning approaches for hydrological drought detection: a PRISMA review (2026). *Water* 18(3), 369](https://www.mdpi.com/2073-4441/18/3/369)
- [Yang et al. (2026). Deep learning for remote sensing-based surface soil moisture monitoring and prediction: a review. *Water* 18(15), 1920](https://www.mdpi.com/2073-4441/18/15/1920)
- [NASA ARSET (2026). Agricultural flash drought detection using SIF and soil moisture data](https://www.earthdata.nasa.gov/s3fs-public/2026-09/arset-2026-sif-part2.pdf)
- [Stocker et al. (2026). Detecting soil moisture drought impacts on ecosystem physiology from Earth observation data (EGUsphere preprint)](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-5000/)
- Noguera, I. et al. (2026). Global Multi-Index Drought (GMID). *Scientific Data*. https://doi.org/10.1038/s41597-026-07904-x (see [GMID notes](C_gmid_best_fit_spei.md))
