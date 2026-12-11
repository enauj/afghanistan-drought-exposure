# Method note: drought exposure of cropland, irrigated cropland and pastoral land per district


## Purpose

The maps show, for each of Afghanistan's 401 districts, how much of its cropland, irrigated cropland and pastoral land lies in areas where severe drought has been frequent in 1995–2024. Two figures are reported:

- **Drought-weighted area (ha):** how much land is exposed, weighted by how often drought occurs there.
- **Drought level (0–2):** the same weighting divided by the district's total land of that type. It shows how drought-prone the land is, independent of how much land the district has.

## Data

| Data               | Description                                                                                                                                       |
|--------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Drought index      | Global Multi-Index Drought dataset (GMID), SPEI-3 and SPEI-6, best-fit version, monthly, 0.1° grid (about 10 km), 1995–2024 (Noguera et al. 2026) |
| Cropland           | Cropland mask 2022, about 250 m [source to confirm]                                                                                               |
| Irrigated cropland | Irrigated crop mask, 250 m [source and year to confirm]                                                                                           |
| Pastoral land      | Pastoral land mask, 30 m [source to confirm]                                                                                                      |
| Districts          | Afghanistan ADM2 boundaries, 401 districts, COD-AB V_02 (17 Nov 2021) [publisher to confirm]                                                      |

## Method

### 1. Drought months

The **SPEI** (Standardised Precipitation-Evapotranspiration Index) compares the water balance of the last 3 months (SPEI-3) or 6 months (SPEI-6) with what is normal for that place and time of year. The water balance is precipitation minus the atmosphere's evaporative demand. SPEI is standardised: for each place and calendar month, its values follow a standard normal distribution (mean 0, standard deviation 1). A value of **−1.5 or below** marks a severe drought. The probability of a value of −1.5 or below under that distribution is **6.7 %**, so in a stable climate about 6.7 % of months are drought months.

For each 0.1° grid cell we count the months with SPEI ≤ −1.5:

- **SPEI-3, wet season:** 3-month periods ending December to May, i.e. October–December up to March–May. These cover the rain and snow that decide the rainfed wheat harvest, spring pasture and snowmelt for irrigation. 180 months in total.
- **SPEI-6, all months:** every 6-month period of the year. 360 months in total.

The **drought-month share** is the number of drought months divided by the number of months counted.

### 2. Drought classes

The share is grouped into four classes, defined as multiples of the 6.7 % expected in a stable climate:

| Class | Drought-month share | Meaning                              | Weight |
|-------|---------------------|--------------------------------------|--------|
| 1     | ≤ 6.7 %             | No more drought months than expected | 0      |
| 2     | 6.7–10.0 %          | Up to 1.5 times as many as expected  | 1      |
| 3     | 10.0–13.4 %         | 1.5 to 2 times as many               | 1.5    |
| 4     | > 13.4 %            | More than twice as many              | 2      |

### 3. Land area per class and district

The land masks are placed on a grid of about 250 m that fits exactly inside the 0.1° drought grid. Each 250 m cell takes the drought class of the 0.1° cell it lies in and the district that contains its centre. Its area is calculated on the WGS84 ellipsoid. Summing these areas gives, for each district, the hectares of cropland, irrigated cropland and pastoral land in each drought class.

### 4. Weighting

- **Drought-weighted area (ha)** = 0 × area in class 1 + 1 × class 2 + 1.5 × class 3 + 2 × class 4.
- **Drought level (0–2)** = drought-weighted area ÷ total area of that land type in the district.
  - 0 means all the land is in class 1; 2 means all of it is in class 4.
  - 1.5 corresponds to land that, on average, has 1.5 to 2 times the expected number of drought months.

## Reading the maps

- **Drought level shows how drought-prone the land is**, not how much land is affected. Districts with very little land of a type (e.g. urban districts with a few hundred hectares of cropland) can still score high. Use the drought-weighted area to see where most exposed land is.
- **Districts without irrigated land in the source layer have no value** (38 districts) and are shown separately.
- **The three land types overlap.** Rainfed cropland is often also used for grazing: 42 % of cropland is also mapped as pastoral land. The three maps should be read side by side, not added up.

## Limitations

- **Drought frequency, not water scarcity.** SPEI measures how unusual conditions are compared with each place's own climate, not how dry a place is. A desert and a wet mountain valley in a normal year both score 0.
- **1995–2024 was drier than a stable climate.** Almost all of the country (about 97 % of cells for SPEI-3) has more drought months than the 6.7 % expected. Part of this may be due to rising temperatures increasing evaporative demand, not only to lower precipitation.
- **Resolution.** The drought data has a resolution of about 10 km, so small districts take their drought class from only one to three grid cells. Precipitation data is less reliable in high mountains with few weather stations.
- **Snowmelt and irrigation are not captured.** SPEI describes precipitation and evaporative demand. Irrigated areas fed by snowmelt or groundwater can be affected differently from what SPEI shows.
- **Land masks.** The irrigated mask appears incomplete in the south (Kandahar, Zabul, Nimroz, the desert areas of Helmand), so irrigated exposure there is underestimated.
- **Classes and weights are expert choices.** They follow the drought definition (multiples of the expected frequency), but other choices would shift the results.

## Sources

- Noguera, I., Bulut, B., Chevuturi, A., Barker, L. J. & Hannaford, J. (2026). Global Multi-Index Drought (GMID): a multiscalar high-resolution dataset from 1980 to near present. *Scientific Data*. https://doi.org/10.1038/s41597-026-07904-x. Data: https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b
- Cropland mask 2022: 
- Irrigated crop mask: 
- Pastoral land mask: 
- Afghanistan ADM2 boundaries, 401 districts, COD-AB V_02:
- Processing: HeiGIT, scripts `SPEI-3/02_drought_month_share.py`, `04_reclassify_drought_month_share.py`, `05_cropland_by_drought_class_adm2.py`
