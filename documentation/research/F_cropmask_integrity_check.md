---
tags:
  - HeiGIT
  - drought
  - GIS
  - afghanistan
  - cropmask
  - QA
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# Crop mask integrity check

11 Dec 2026 · @Elias Naujoks · Draft

## Question

Three crop masks were added to `data/input/cropmasks/`. Are the files intact, and is the irrigated crops layer usable for splitting drought exposure into irrigated and rainfed cropland?

## Short answer

- **All three files are intact.** Every pixel reads without errors, there are no NaN or infinite values, and the values are as expected for masks.
- **The irrigated layer is positioned correctly but looks incomplete.** It covers about 0.9 million ha and misses most of the irrigated land in the arid south (Kandahar, Zabul, Nimroz, the Helmand desert).
- **The pastoral and cropland masks overlap.** 42 % of Cropland 2022 cells are also marked as pastoral.

## Files

| File | Values | Area | Grid | CRS | Data type | Nodata |
|---|---|---|---|---|---|---|
| `irrigated_crops_Afg.tif` | 1 only; everything else nodata | ~0.90 million ha (144,446 pixels) | 250 m, 6081 × 5002 | Custom Albers equal-area (centre 67°E, standard parallels 30.67°N / 37.33°N), no EPSG code | float64 | −1.7e308 |
| `AF_109_Cropland_2022.tif` | 0 / 1 | ~7.8 million ha | 0.0025°, 5766 × 3645 | EPSG:4326 | float32 | float32 minimum (not used; 0 outside the country) |
| `AF_113_pastoral_land.tif` | 0 / 1, 255 = nodata | ~29 million ha | 30 m, 43687 × 33416 | EPSG:32642 (UTM 42N) | uint8 | 255 (51 % of the rectangle, outside the country) |

None of the files are tiled or have overviews. The pastoral layer is about 1.5 billion pixels, so reading it whole is slow and needs about 1.5 GB of memory.

## Method

All checks were done in Python (rasterio, geopandas). The scripts were throwaway versions outside the repository.

1. **Read test:** read every file row block by row block and counted read errors, NaN, infinite and nodata values, and the distinct values.
2. **Position:** converted the irrigated pixel centres to WGS84 and tested them against the ADM0 boundary and the Cropland 2022 grid.
3. **Shift test:** recomputed the overlap with cropland for shifts of −4 to +4 cropland cells in each direction, to detect a misregistration.
4. **Per province:** reprojected the irrigated mask onto the Cropland 2022 grid (nearest neighbour) and summed the area per ADM1 province with latitude-corrected cell areas.
5. **Pastoral overlap:** resampled the pastoral layer to the Cropland 2022 grid (majority value) and cross-tabulated the two masks.

## Results: irrigated layer

### Position

- **Inside Afghanistan:** 99.94 % of irrigated pixels (82 outside, along the border).
- **On cropland:** 83.6 % of irrigated pixels fall on Cropland 2022 cells.
- **Shift test:** the overlap peaks at 86.6 % with a shift of one cropland cell (~250 m) to the north-west, and falls off smoothly in all directions. This is a sub-pixel difference between a 250 m grid and a 0.0025° grid, not a misregistration.
- **Off-cropland pixels:** these are mostly single-pixel slivers on the edges of irrigated areas (red in the map below).

![Irrigated mask over Cropland 2022](../../results/figures/qa/cropmask_irrigated_vs_cropland_2022.png)

*Grey: cropland only. Blue: irrigated on cropland. Red: irrigated off cropland.*

### Coverage

| Province | Cropland 2022 (ha) | Irrigated (ha) | Irrigated on cropland (ha) | Irrigated / cropland |
|---|---|---|---|---|
| Kunduz | 305,948 | 135,155 | 131,316 | 0.44 |
| Helmand | 450,759 | 124,109 | 108,823 | 0.28 |
| Nangarhar | 202,167 | 78,813 | 67,862 | 0.39 |
| Herat | 641,080 | 63,483 | 52,151 | 0.10 |
| Takhar | 407,528 | 53,078 | 49,007 | 0.13 |
| Khost | 144,837 | 50,365 | 41,586 | 0.35 |
| Baghlan | 386,168 | 44,303 | 41,629 | 0.11 |
| Farah | 172,674 | 35,963 | 21,996 | 0.21 |
| Uruzgan | 147,912 | 35,031 | 28,549 | 0.24 |
| Balkh | 341,401 | 29,621 | 26,057 | 0.09 |
| Laghman | 89,638 | 22,153 | 16,525 | 0.25 |
| Ghazni | 259,520 | 20,922 | 14,302 | 0.08 |
| Parwan | 68,037 | 17,504 | 17,041 | 0.26 |
| Kandahar | 291,719 | 17,092 | 14,119 | 0.06 |
| Kunar | 127,070 | 17,023 | 12,599 | 0.13 |
| Paktika | 62,197 | 16,902 | 4,004 | 0.27 |
| Jawzjan | 229,611 | 16,631 | 11,849 | 0.07 |
| Kapisa | 42,473 | 15,067 | 14,642 | 0.35 |
| Badakhshan | 458,131 | 14,535 | 11,958 | 0.03 |
| Logar | 54,814 | 14,317 | 12,938 | 0.26 |
| Maidan Wardak | 132,968 | 12,565 | 9,127 | 0.09 |
| Daykundi | 97,355 | 10,305 | 6,730 | 0.11 |
| Paktya | 108,395 | 9,626 | 7,356 | 0.09 |
| Sar-e-Pul | 333,707 | 8,957 | 7,942 | 0.03 |
| Kabul | 78,976 | 8,164 | 6,282 | 0.10 |
| Samangan | 390,031 | 5,673 | 5,086 | 0.01 |
| Bamyan | 152,896 | 5,264 | 3,096 | 0.03 |
| Zabul | 118,496 | 4,626 | 1,997 | 0.04 |
| Faryab | 562,039 | 4,477 | 3,641 | 0.01 |
| Nuristan | 105,784 | 3,866 | 996 | 0.04 |
| Ghor | 445,768 | 3,521 | 1,164 | 0.01 |
| Nimroz | 40,867 | 2,055 | 138 | 0.05 |
| Badghis | 347,397 | 1,654 | 1,585 | 0.00 |
| Panjsher | 18,981 | 1,499 | 987 | 0.08 |
| **Total** | **7,817,344** | **904,319** | | **0.12** |

**Why this looks incomplete:**

- **The national total is low.** 0.9 million ha is well below the national irrigated-area estimates I know of, which are usually around 2–3 million ha. These are from memory and the figures and their sources (e.g. FAO AQUASTAT) still need checking.
- **The arid south is mostly missing.** Rainfed farming is hardly possible with the low precipitation there, so nearly all cropland should be irrigated. The layer marks only 6 % of Kandahar's cropland as irrigated, 4 % of Zabul's, 5 % of Nimroz's and 28 % of Helmand's.
- **On the map:**
  - **Kandahar:** most of the Arghandab valley around the city appears as cropland only.
  - **Helmand:** the desert farmland west of the main valley (around 64.1°E, 31.4–31.5°N) is missing. This is most likely the solar-pump groundwater expansion since about 2013 ([VHI caveats](D_VHI_caveats.md), point 10), which suggests the layer predates it.
- **Signs of a hand-drawn source.** Some edges are perfectly straight, e.g. in Kunduz around 69.12°E and 36.64°N. The layer was probably drawn as polygons and then converted to a raster at 250 m.
- **Mismatch in Paktika and Nimroz.** Only 24 % (Paktika) and 7 % (Nimroz) of the irrigated pixels fall on Cropland 2022. Either the two layers disagree on where farmland is, or one of them is outdated.

### Format points

- **No 0 class:** "not irrigated" and "no data" cannot be told apart. This is fine for a mask, but the layer cannot show where irrigation was mapped as absent.
- **float64** is unnecessary for a 0/1 layer. uint8 would be a fraction of the size.
- **Custom CRS:** Albers equal-area without an EPSG code. It reprojects correctly with rasterio/PROJ, but keep the WKT if the file is converted.

## Results: pastoral land vs cropland

| Cropland 2022 | Share of cells also marked pastoral |
|---|---|
| 0 (no cropland) | 47.7 % |
| 1 (cropland) | 42.0 % |
| Irrigated pixels | 5.7 % (8,214 of 144,446) |

The pastoral layer marks 42 % of cropland as pastoral, but hardly any irrigated land. It probably includes rainfed cropland and fallow land that is used for grazing. The two masks are therefore not exclusive classes. If exposure is split into irrigated, rainfed and pastoral land, we need a priority rule, e.g. irrigated > cropland > pastoral.

## Recommendation

1. **Clarify where the irrigated layer comes from** (organisation, year, definition) before using it.
2. **If it is outdated or covers only part of the irrigated land**, consider:
   - **FAO's 2010 land cover of Afghanistan**, which has two irrigated classes (intensively and intermittently irrigated).
   - **A rule-based split:** treat all Cropland 2022 in arid zones (e.g. aridity index below 0.2 from the [aridity layer](B_Drought%20definition%20-%20anomaly%20vs%20aridity.md)) as irrigated, and use the irrigated layer only in wetter zones.
3. **Set a priority rule for overlapping masks** before computing exposure per land use.
4. **Convert the masks to a common grid** (e.g. the Cropland 2022 grid or the GMID 0.1° grid as fractions) once the sources are settled, and store them as uint8 with a defined 0 class.

## Open questions

- What are the source, reference year and definition of `irrigated_crops_Afg.tif`? Does "irrigated" include intermittently irrigated land?
- What are the sources of `AF_109_Cropland_2022.tif` and `AF_113_pastoral_land.tif`? Does the pastoral layer intentionally include fallow and rainfed cropland?
- At what resolution do we want the masks for the exposure step: 1 km fractions, or the native grids?
