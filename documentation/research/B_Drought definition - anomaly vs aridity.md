---
tags:
  - HeiGIT
  - drought
  - GIS
  - afghanistan
  - SPEI-6
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
# Drought definition: anomaly vs. aridity

30 Nov 2026 · @Elias Naujoks · Draft

## Question

The drought event definition (at least 3 consecutive months with SPEI-6 ≤ −1.5) only measures anomalies, that is, how much drier a month is than normal for that pixel. It ignores how much water there is in absolute terms. It would be odd if Myanmar had a higher drought event share than Afghanistan when Afghanistan is much drier and has more problems with water scarcity.

## Is Afghanistan much drier than Myanmar?

Yes, by a factor of about six in mean annual precipitation:

| | Mean annual precipitation | Driest regions |
|---|---|---|
| Afghanistan | ~320–340 mm (1991–2020, CRU via World Bank CCKP) | South-west < 150 mm, north-east mountains > 1,000 mm |
| Myanmar | ~2,050 mm (1991–2020, CRU); ~2,350 mm in ERA5 | Central Dry Zone 500–1,000 mm |

The exact figures differ by dataset (CRU vs. ERA5) and CCKP version, but the order of magnitude is clear. Even Afghanistan's wetter areas are drier than Myanmar's Central Dry Zone.

## What our indicator shows

- **Between countries:** the event-month share is similar in both, with a mean of 7.3 % for Afghanistan (step 04, all months) and 6.4 % for Myanmar.
- **Within Afghanistan:** the hyper-arid south (Registan) has the *lowest* event-month share in the country.

This follows from how SPEI is built. Each pixel is standardised against its own climate, so a desert in a normal year scores 0, the same as a rainforest in a normal year. SPEI measures how unusual conditions are, not how dry they are.

## Three different concepts

| Concept | Question | Measured by |
|---|---|---|
| **Drought** (shock) | Is it drier than usual here? | SPEI, our event-month share (S_event) |
| **Aridity** (climate) | How little water is there normally? | Aridity index: precipitation / potential evapotranspiration (P/PET) |
| **Water scarcity** (supply vs. demand) | Is there enough water for the people and fields that depend on it? | Water stress, groundwater decline (e.g. WRI Aqueduct) |

The current indicator only covers the first.

## Why absolute precipitation should not go into the event definition

Each obvious way of adding absolute amounts to the event definition goes wrong:

- **Deficit in mm.** This makes wet countries look worse, not dry ones. A 20 % shortfall on 2,000 mm is 400 mm; a 50 % shortfall in an Afghan desert is 50 mm.
- **Absolute threshold**, e.g. "an event only counts if 6-month precipitation is below X mm". Deserts would be in permanent drought. This measures aridity, not events, and the right X depends on the crop.
- **Percent of normal** (the UNEP/UNICEF rule used for the Myanmar INFORM scores: less than 50 % of baseline precipitation for 3 consecutive months). This is still relative. It flags drylands more often only because their rainfall varies more from year to year, not because water is scarcer.

## Proposal: aridity as a second hazard dimension

Keep the event definition as the shock measure and add aridity as a separate dimension.

**1. Aridity layer.** Two options:

- **Global Aridity Index v3** (Zomer et al. 2022, about 1 km, global). Fast to use and comparable across countries.
- **P/PET computed from ERA5** for 1991–2020. Consistent with the GDO SPEI-6 inputs.

Classify with the UNEP aridity classes:

| Class | Aridity index (P/PET) |
|---|---|
| Hyper-arid | < 0.05 |
| Arid | 0.05–0.2 |
| Semi-arid | 0.2–0.5 |
| Dry sub-humid | 0.5–0.65 |
| Humid | > 0.65 |

**2. Combine with S_event.** Two options:

- A **bivariate matrix** of S_event class × aridity class. Transparent, and easy to map.
- An **aridity weight** multiplied onto the DPI class weight. Simpler to aggregate, but the two effects can no longer be told apart.

The matrix is preferred.

**3. Water scarcity as a separate indicator.** Aqueduct water stress and groundwater decline cover the supply and demand side. In Afghanistan this captures irrigation and groundwater pressure (e.g. Kabul's falling groundwater), which SPEI cannot see.

**4. ASI stays the impact check.** Crop stress already reflects how much water was actually available.

**Caveat.** Aridity is partly absorbed by how people adapt, through irrigation and herding. The Registan is very arid but almost uninhabited, so the exposure layers (population, cropland) will dampen it. This is a reason to keep aridity as a visible separate dimension rather than hide it in a weight.

## Open questions

- **Will Welthungerhilfe compare scores between Myanmar and Afghanistan, or only rank districts within each country?**
  - Between countries: the aridity dimension is essential.
  - Within Afghanistan only: still relevant, because the south and the north-east differ so much, but less critical.
- Which aridity source: Global Aridity Index v3 (fast, global) or ERA5 P/PET (consistent with GDO)?
- How to combine: bivariate matrix or weight?

## Next step

1. Get the Global Aridity Index for Afghanistan, and for Myanmar to check the cross-country comparison.
2. Make a map of S_event against aridity class.

## Sources

- [Red Cross Red Crescent Climate Centre, Afghanistan country profile 2024](https://www.climatecentre.org/wp-content/uploads/RCCC-Country-profiles-Afghanistan_2024_final.pdf)
- [Red Cross Red Crescent Climate Centre, Afghanistan country profile 2022](https://www.climatecentre.org/wp-content/uploads/RCCC-Country-profiles-Afghanistan_2022-New-V2-1.pdf)
- [World Bank CCKP, Afghanistan climatology (CRU)](https://climateknowledgeportal.worldbank.org/country/afghanistan/climate-data-historical)
- [SIPRI/NUPI, Climate, Peace and Security Fact Sheet: Myanmar 2024](https://www.sipri.org/sites/default/files/2024-05/01_sipri-nupi_fact_sheet_myanmar_may_0.pdf)
- [Red Cross Red Crescent Climate Centre, Myanmar country profile 2024](https://www.climatecentre.org/wp-content/uploads/RCCC-Country-profiles-Myanmar_2024_final.pdf)
- [World Bank CCKP, Myanmar climatology (CRU)](https://climateknowledgeportal.worldbank.org/country/myanmar/climate-data-historical)
- [Worldometer, Myanmar (ERA5 figure)](https://www.worldometers.info/countries/myanmar/)
- Zomer, R. J., Xu, J. & Trabucco, A. (2022). Version 3 of the Global Aridity Index and Potential Evapotranspiration Database. _Scientific Data_ 9, 409. https://doi.org/10.1038/s41597-022-01493-1
- Myanmar notes: "Drought SPEI-12 Index Comparison and Validation" (internal), for the UNEP/UNICEF percent-of-normal definition and the DPI.
