---
tags:
  - HeiGIT
  - drought
  - Humanitarian
  - GIS
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
CDI can help you check the method, but it shouldn't be your main hazard indicator. (It's produced by the JRC European/Global Drought Observatory; OCHA only redistributes the Afghanistan version on HDX.)

**Why CDI works as a check but not as the hazard layer**

- **Strengths:** it combines rainfall anomaly (SPI), soil moisture and vegetation greenness (fAPAR). It classifies conditions as watch, warning, alert or recovery, so an "alert" means vegetation has actually responded. That's closer to real agricultural impact than SPEI alone.
- **The record is too short.** The HDX Afghanistan version covers only 2015 to Sept 2025, roughly 10 years. Your SPEI-6 run covers 30 years. Ten years holds only a few drought episodes, mostly 2018 and 2021–23, so a frequency-based hazard score would mostly reflect those events.
- **It's built for monitoring, not frequency.** The classes are tuned for real-time monitoring, and the method has changed across versions. Counting how often each pixel was in "alert" is less defensible than counting SPEI-6 events.
- **It doesn't match Myanmar.** You'd lose comparability with the Myanmar run.

The best use is as a validation layer. Check whether districts with high SPEI-6 event share also had CDI warning or alert status in 2018 and 2021–23.

**Other options**

|Indicator|Fit for Afghanistan|Recommended use|
|---|---|---|
|FAO ASI (Agricultural Stress Index)|Cropland and pasture only, 1984 to present, based on vegetation response. FAO also publishes a ready "historical drought frequency" product. You already have a GEE script for it.|Strongest complement. Either validation or a second hazard indicator based on actual crop stress.|
|CHIRPS-based SPI|0.05° resolution (about 5 km), from 1981, rainfall only. The Protection Cluster/ICCT drought analysis used it for Afghanistan's 401 districts.|A resolution check for small districts. Also matches what partners on the ground use.|
|VCI / VHI (vegetation condition)|MODIS or NOAA, used by FAO for Afghanistan's 2022 and 2023 drought assessments|Validation|
|Snow or soil moisture anomalies (GDO, ERA5-Land, FLDAS)|Covers the snowmelt and irrigation gap that SPEI-6 misses|Optional extra layer for irrigated areas|
|ERA5–Drought SPEI from the Copernicus Climate Data Store|Same index, back to 1940, includes ensemble uncertainty|An alternative source if you want a longer baseline|
|GDO RDrI-Agri (Risk of Drought Impact for Agriculture)|Already combines exposure and vulnerability|**Avoid.** Using it as hazard would double-count exposure and vulnerability in your risk index.|

**My recommendation:** keep SPEI-6 event share as the hazard indicator, because it's long, consistent and comparable to Myanmar. Add ASI drought frequency as a second, impact-based indicator or as the main validation. Use CDI only to check the 2015–2025 events. That combination also covers the snowmelt and irrigation weakness, since ASI responds to crop stress whether it comes from rain or from irrigation shortfalls.

Want me to add this as an "Alternative and complementary indicators" section in the pre-documentation?

Sources:

- [Afghanistan: Combined Drought Indicator (HDX catalogue entry)](https://geo.btaa.org/catalog/6e8f30fd-2929-46e3-b77a-674fce19e218)
- [GDO RDrI-Agri dataset (JRC)](https://data.jrc.ec.europa.eu/dataset/b4727c91-955f-4e2f-b0cf-dd64145b57e7)
- [Afghanistan Drought (SPI) and Protection Risks technical note, Global Protection Cluster, Oct 2025](https://globalprotectioncluster.org/sites/default/files/2026-07/Technical%20Note%20-%20Afghanistan%20%E2%80%93%20Integration%20of%20Drought%20%28SPI%29%20and%20Protection%20Risks%20Severity_v101025.pdf)
- [FAO: Assessment of agricultural drought severity in Afghanistan, 2022](https://www.fao.org/3/cc8265en/cc8265en.pdf)
- [ERA5–Drought (Copernicus Climate Data Store)](https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly)