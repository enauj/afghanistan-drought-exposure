---
tags:
  - HeiGIT
  - drought
  - GIS
  - afghanistan
  - VHI
  - ASI
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# VHI as an agricultural drought indicator: caveats

11 Dec 2026 · @Elias Naujoks · Draft

## Question

Can we build an agricultural drought recurrence share for 1996–2025 from FAO's Vegetation Health Index (VHI), next to the SPEI indicators? The CDI cannot do this because its record only starts around 2012–2015 (see [CDI and alternatives comparison](A_Claudes%20CDI%20and%20alternatives%20comparison.md)).

Two routes:

1. **Use FAO's ready-made Historic Agricultural Drought Frequency layer (HDF).**
2. **Recompute a per-pixel frequency from FAO's seasonal VHI rasters.**

## Route 1: the HDF layer is district-level ASI, not per pixel

The feasibility review left open whether HDF is computed per pixel or rasterised from GAUL-level ASI. It is rasterised from GAUL level 2.

**Evidence:**

- **Formula in the metadata:** number of years in which the "land affected" exceeded 30 % (or 50 %), divided by (2025 − 1984 + 1), × 100. "Land affected" is the ASI, i.e. the share of cropland or grassland pixels in a **GAUL level 2 unit** with seasonal VHI below 35.
- **Source file names:** FAO's file pattern is `PEy_ASy_C1_s1_g2_t30.tif`. Here `g2` most likely stands for GAUL level 2 (an inference from the name).
- **Map:** the tiles show flat values across whole districts, clipped to the cropland mask ([map](../../results/figures/qa/FAO_HDF_cropland_GS1_AL30_vs_ADM2.png)). This is easiest to see in Pakistan and in northern Afghanistan.
- **Point values:** I sampled 40 random points in each of 12 northern and western OCHA districts through FAO's public tile service (WMTS GetFeatureInfo; cropland, season 1, 30 %).
  - Each district has only 1–3 distinct values. For example, all 33 cropland points in Rustaq are 17 %, and all 9 in Shindand are 29 %.
  - Where a district has more than one value, the GAUL2 and OCHA ADM2 boundaries probably do not match.
  - All values are multiples of 1/42 (10, 12, 14, 17, … 38 %), i.e. a count of years out of 1984–2025.

![FAO HDF cropland, season 1, 30 % threshold, with OCHA ADM2 boundaries](../../results/figures/qa/FAO_HDF_cropland_GS1_AL30_vs_ADM2.png)

**Layers:** 8 in total: cropland or grassland × season 1 or 2 × 30 % or 50 % affected area.

**Access:**

- **Map tiles and point values:** public through the WMTS.
- **GeoTIFFs:** in FAO's Google Cloud bucket. Anonymous downloads are refused (HTTP 403), so this needs a Google sign-in or access granted by FAO.

**Implications:**

- **District resolution only:** HDF has the same GAUL-to-ADM2 problem as the ASI tables and holds no information below the district.
- **Neighbours decide:** a cropland pixel counts as "in drought" when 30 % of its whole GAUL district was stressed, not when the pixel itself was.
- **Fixed period:** it always covers 1984–2025 and cannot be cut to 1996–2025 to match SPEI.
- **Unit:** it counts years per season, not months.

**Use:** HDF works as a quick district-level cross-check. Map it to ADM2 with the cropland-weighted crosswalk (option 3 in the [feasibility review](A_Afghanistan%20Drought%20Exposure%20Index%20Feasibility%20Review.md)). The World Bank's "Counting people at high risk" study uses the same layer, so it also offers a point of comparison. It is not a per-pixel hazard indicator.

## Route 2: recompute from per-pixel seasonal VHI

**Data:** FAO mapset **MVHI-A**: weighted mean VHI over the growing season, per pixel, year, season (1 or 2) and land cover (cropland or grassland), 1 km, 1984–2025. It is the per-pixel input of the ASI. Monthly VHI (VHI-M) also exists if we want our own season windows.

**Indicator:** per pixel, the share of seasons from 1996 to 2025 with weighted mean VHI below 35. Compute cropland and grassland separately, with season 1 first (winter and spring wheat, spring pasture). Aggregate to ADM2 over the masked pixels.

**Access:** the same Google Cloud bucket as HDF, or FAO's Earth Engine assets on request. Each MVHI-A file is 36–85 MB global, so 30 years × 2 land covers is about 4 GB.

## Caveats

### A. What VHI measures

1. **It measures impact, not hazard.**
   - VHI shows how vegetation responded. Irrigation keeps crops green during a precipitation drought, so the indicator mixes hazard with vulnerability.
   - If the risk model later adds a vulnerability component that includes irrigation, irrigation would be counted twice.
   - Keep VHI as a separate agricultural drought indicator. Do not merge it into the SPEI hazard score.
2. **The temperature component fails where cold limits growth.**
   - VHI = 0.5 × VCI + 0.5 × TCI. TCI assumes that warmer than usual means more stress.
   - Where temperature rather than water limits growth (high altitude, early in the season), NDVI and land surface temperature are positively correlated. A warm spring then reads as stress even though it helps growth.
   - Karnieli et al. (2010) conclude that VHI should only be used in areas and periods where the correlation is negative.
   - This is relevant for the central highlands and Badakhshan. Test VCI alone in those areas, or flag them.

### B. Data record

3. **Before March 2007 the "1 km" data are 16 km data.**
   - ASIS uses METOP-AVHRR at 1 km from March 2007 onwards.
   - The years 1984–2007 come from NOAA-AVHRR at 16 km, inter-calibrated to METOP and resampled to 1 km by inverse distance interpolation.
   - So 11 of our 30 years have no real 1 km detail. Narrow irrigated valleys are blurred with the desert or mountains around them.
   - Check for a step change at 2007, e.g. drought share 1996–2006 against 2007–2025.
4. **Min–max normalisation reads trends as drought.**
   - VCI scales NDVI between the pixel's minimum and maximum over the reference period (ASIS: 1984–2014). TCI does the same for temperature.
   - Long-term greening (irrigation expansion), browning (degradation, a falling water table) or warming shift the whole series. Part of the "drought share" then reflects the trend, not single bad seasons.
5. **Noise is amplified where vegetation is sparse.** In rangeland and at the margins of rainfed areas the NDVI range (max − min) is small, so small errors produce large VCI swings. This matters most for the grassland layer.
6. **Snow and clouds.** Winter and early-spring snow in the highlands leaves gaps (flags 251–253) or few valid dekads in the season mean. Check the flag share per pixel.
7. **Thresholds are not standardised.** SPEI ≤ −1.5 has a fixed expected frequency (about 6.7 %). VHI < 35 does not: its baseline frequency depends on the shape of each pixel's distribution. VHI shares are therefore less comparable between pixels than SPEI shares. They are also not on the same scale as the SPEI month shares, so they should not be added together.

### C. Crop mask and season calendar

8. **The crop mask is static.** Global ASIS uses GLC-Share, which "does not reflect the actual cropping patterns" (FAO FAQ).
   - New farmland is missing from it, e.g. the irrigated desert in the south-west (point 10).
   - Rainfed (lalmi) land that is left fallow still counts as cropland. In a dry year farmers may not sow at all, and the bare field reads as drought. That is partly a real drought impact, but it also mixes in planting decisions.
9. **The season calendar is fixed.** Start and end of season come from SPOT-Vegetation 1999–2011, the same dates every year. In reality Afghanistan's wheat calendar shifts with altitude and from year to year, and irrigated areas grow a second crop after wheat (season 2). See the [seasonal calendar](C_afghanistan_seasonal_calendar.md).

### D. Changes in Afghanistan that are not drought

10. **Solar-powered groundwater irrigation in the south-west.**
    - Solar pumps arrived in Helmand around 2013 and spread rapidly in 2019–2023.
    - Alcis estimates that more than one million hectares of former desert are now farmed, almost twice the surface-irrigated area.
    - Effects on VHI:
      - It shows up as greening in the normalisation (point 4).
      - Most of the new fields are probably outside the static crop mask (point 8).
      - As the water table falls, future abandonment will look like drought.
11. **The 2022–23 opium ban.** Poppy cultivation in Helmand fell by about 99 % (129,000 ha to 740 ha). Fields that were left fallow or switched crops change the vegetation signal in the same years as the real droughts of 2021–2023, so the two effects are hard to separate.
12. **Other vegetation loss.** Conflict, displacement, the returns from Iran and Pakistan in 2023–2025, land abandonment, locusts, frost and floods all lower VHI. Every one of them counts as "drought".

## Recommendation

1. **HDF only as a district-level cross-check.** Use cropland, season 1, 30 %, mapped to ADM2 with the cropland-weighted crosswalk. Compare its district ranking with S_event.
2. **If we recompute (MVHI-A, 1996–2025, VHI < 35):**
   - Report 1996–2006 and 2007–2025 separately (point 3).
   - Flag or test VCI-only in the highlands (point 2).
   - Flag the Helmand/Kandahar desert irrigation zone and treat 2023 with care in the south (points 10–11).
   - Keep it as a separate agricultural drought indicator, not part of the SPEI hazard score (point 1).
   - Validate against documented drought years and the SPEI-6 event years.

## Open questions

- **Access:** request FAO's Earth Engine or Cloud bucket access for MVHI-A, or download the files signed in with a Google account?
- **Value scale:** is MVHI-A stored as 0–100 or 0–1? The FAQ writes the threshold as 0.35. Check after the first download.
- **Seasons:** which ASIS season corresponds to the Afghan wheat season in each region? Check the FAO phenology layer (PHE) for Afghanistan.
- **Highlands:** how do we define the area where VHI is unsuitable: an elevation threshold, or an NDVI–LST correlation test per pixel?

## Sources

- [FAO ASIS FAQ (ASI, VHI, crop mask, phenology, reference period 1984–2014)](https://www.fao.org/giews/earthobservation/faq.jsp)
- [FAO catalogue: Historic Agricultural Drought Frequency, global 1 km](https://data.apps.fao.org/catalog/iso/f8568e67-46e7-425d-b779-a8504971389b)
- [FAO GISMGR API: HDF mapset (file pattern, flags)](https://data.apps.fao.org/gismgr/api/v2/catalog/workspaces/ASIS/mapsets/HDF)
- [FAO GISMGR API: MVHI-A mapset (seasonal mean VHI per pixel)](https://data.apps.fao.org/gismgr/api/v2/catalog/workspaces/ASIS/mapsets/MVHI-A)
- [FAO ASIS WMTS layers](https://www.fao.org/giews/earthobservation/open_WMS.jsp?dataset_id=HDF)
- Rojas, O., Vrieling, A. & Rembold, F. (2015). FAO's AVHRR-based Agricultural Stress Index System (ASIS) for global drought monitoring. *International Journal of Remote Sensing*. https://doi.org/10.1080/01431161.2015.1126378
- [FAO: Protocol for country-level ASIS calibration (METOP/NOAA inter-calibration)](https://openknowledge.fao.org/server/api/core/bitstreams/246573a9-40a1-49aa-b384-c2e2ae4fd3b3/content)
- [UNESCAP / FAO presentation on ASIS (NOAA 1984–Mar 2007 simulated as METOP)](https://www.unescap.org/sites/default/files/17.%20FAO%20From%20Global%20Agriculture%20Drought%20Monitoring%20to%20Country%20Level%20using%20Geospatial%20Information.pdf)
- Karnieli, A. et al. (2010). Use of NDVI and land surface temperature for drought assessment: merits and limitations. *Journal of Climate* 23(3), 618–633. https://doi.org/10.1175/2009JCLI2900.1
- [Mansfield / Alcis (2023): Will opium poppy cultivation return to Afghanistan?](https://www.alcis.org/post/opium-poppy-return)
- [Mansfield / Alcis for XCEPT (2025): Digging an ever-deeper hole, climate change and water management in the Helmand River Basin](https://www.xcept-research.org/publication/digging-an-ever-deeper-hole-the-response-to-climate-change-in-the-helmand-river-basin/)
- [World Bank: Counting people exposed to, vulnerable to, or at high risk from climate shocks (uses HDF)](https://worldbank.github.io/counting-people-climate-risk/docs/1_data.html)
