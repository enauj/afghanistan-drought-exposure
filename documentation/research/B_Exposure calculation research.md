---
tags:
  - HeiGIT
  - drought
  - GIS
  - afghanistan
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# Afghanistan drought exposure: exposure calculation research

30 Nov 2026 · @Elias Naujoks · Draft

## Decision

Add population now. The Myanmar method (Drought-Exposed Population Index, DPI) is already defined, and the population step does not depend on the open decision about the season filter (all months vs. Mar–Jun end months, see [04_drought_recurrence_event_share](../WIP_documentation/04_drought_recurrence_event_share.md)). The aggregation script takes the S_event raster as an input, so a change of hazard run only means a rerun.

## Method carried over from Myanmar

From the Myanmar notes ("Drought SPEI-12 Index Comparison and Validation", final section "Clean Documentation of updated model"):

- Hazard: share of months inside drought events (S_event). An event is at least 3 consecutive months with SPEI-6 ≤ −1.5, over 360 months (1996–2025).
- S_event is classified into four exposure classes with ordinal weights:

| Exposure class | Share of months in drought events | Weight |
|---|---|---|
| Class 1 | 0–5 % | 0 |
| Class 2 | > 5–10 % | 1 |
| Class 3 | > 10–15 % | 2 |
| Class 4 | > 15 % | 3 |

- Population per class and district: P₁–P₄.
- DPI = (0 × P₁ + 1 × P₂ + 2 × P₃ + 3 × P₄) / total population. Range 0–3.
- Interpretation: people living where severe drought conditions recurred in the past 30 years. Not a measure of drought impact or vulnerability, and the weights are ordinal, not a severity measure.

## Problem: the Myanmar classes barely separate Afghan districts

Share of Afghan SPEI-6 pixels per class (from step 04):

| Hazard run | Class 1 (≤ 5 %) | Class 2 (5–10 %) | Class 3 (10–15 %) | Class 4 (> 15 %) | S_event P25 / P50 / P75 |
|---|---|---|---|---|---|
| All months | 17.6 % | **72.8 %** | 9.5 % | 0.1 % (1 pixel) | 5.6 / 7.5 / 8.9 % |
| End months Mar–Jun | 19.0 % | **62.4 %** | 17.9 % | 0.7 % | 5.8 / 8.3 / 10.0 % |

Most of the country falls into class 2, so the DPI will be close to 1 in most districts.

**Proposal:**

- Keep the four classes, so the result stays comparable with Myanmar.
- Add the **population-weighted mean S_event** per district as a continuous column. It needs no class edges and separates districts better.

## Points to settle

**1. Population dataset and year.** Use the same WorldPop product as Myanmar (version and year to confirm). Known problems for Afghanistan:

- The last full census was in 1979, so population grids rest on estimates.
- Large numbers of returnees from Iran and Pakistan in 2023–25 are not reflected in older grids.

**2. Total or rural population.** Kabul and the provincial capitals hold a large share of the population. People there are exposed to drought mainly through food prices, not through their own fields.

- Main figure: total population, for consistency with Myanmar.
- Variant: rural population only, using an urban mask such as GHS-SMOD. It fits the agricultural framing of the indicator better.

**3. Overlay method.** Assign each 100 m population pixel the class (and S_event) of the 0.25° SPEI-6 pixel it falls in, then sum per ADM2 district.

- This handles small districts better than averaging SPEI pixels: the hazard grid stays coarse, but people are placed at 100 m.
- It handles border pixels correctly, because only population inside the district boundary is counted.

**4. Caveats for the write-up.**

- Kuchi herders are not captured by residential population grids.
- As for Myanmar, the result describes where people live in relation to recurring drought, not drought impact.

## Second exposure indicator: cropland and rangeland

The Myanmar notes have a "Cropland exposed to severe drought" section that is still empty. For Afghanistan this should be the second exposure indicator. It fits the season framing (rainfed crops and pasture, Mar–Jun end months) better than population.

- **Rainfed cropland:** land cover plus an irrigated-area mask (e.g. FAO land cover, or Pervez et al. 2014 MODIS irrigated areas).
- **Rangeland and livestock:** grassland and shrubland from land cover, or FAO Gridded Livestock of the World (sheep, goats).
- **Outputs per district:** area (or livestock) per exposure class, and the area-weighted mean S_event.

## Planned script 05 (ADM2 aggregation)

**Inputs**

- An S_event raster from step 04.
- A population grid.
- ADM2 boundaries.

**Outputs per district**

| Column | Content |
|---|---|
| `dpi` | Drought-Exposed Population Index (0–3) |
| `pop_class_1` … `pop_class_4` | Population per exposure class |
| `pop_total` | Total population |
| `pop_weighted_s_event` | Population-weighted mean S_event |
| `mean_s_event` | Area-weighted mean S_event (fractional coverage) |
| `n_spei_pixels` | Number of SPEI-6 pixels covering the district (fractional, for QA) |
| rural variants | Same population columns for rural population only, once the urban mask is chosen |

**Needed before starting:** the population dataset and year (same as Myanmar), saved under `data/input/population/`.

## Side note on the Myanmar documentation

The Myanmar notes say "360 months in 10 years"; it should read 30 years.
