# Step 04: Drought recurrence and event-month share

30 Nov 2026 · @Elias Naujoks · WIP

Script: [`scripts/04_drought_recurrence_event_share.py`](../../scripts/04_drought_recurrence_event_share.py)

## Purpose

Compute the drought hazard rasters from the clipped SPEI-6 stack: the event-month share (main indicator), the recurrence of severe-drought months (supporting indicator) and the event descriptors. The script can also count only selected SPEI-6 end months, so that a dry-season filter can be tested.

## Inputs

| Input | Path | Notes |
|---|---|---|
| Clipped GDO SPEI-6 | `data/interim/SPEI-6_AFG_clipped/spe06_m_gdo_YYYYMMDD_AFG.tif` | 360 months, Jan 1996 – Dec 2025, output of step 01 |
| Afghanistan ADM0, ADM1 | `data/input/admin_boundaries/afg_admin_boundaries.shp/afg_admin0.shp`, `afg_admin1.shp` | ADM0 defines "inside Afghanistan" (all_touched, as in step 01); ADM1 only for the map |

## Outputs

Folder: `data/interim/drought_indicators/<label>/`. The label holds the settings, e.g. `SPEI-6_below_-1.5_min_3_months` (all months) or `SPEI-6_below_-1.5_min_3_months_end_03-04-05-06` (Mar–Jun end months).

| File | Content |
|---|---|
| `<label>_event_month_share.tif` | S_event, float32 0–1 |
| `<label>_recurrence_rate_percent.tif` | S_month, float32 in % |
| `<label>_event_count.tif` | Number of events, uint16 |
| `<label>_event_month_count.tif` | Counted months inside events, uint16 |
| `<label>_max_event_duration_months.tif` | Longest event (full length), uint16 |
| `<label>_valid_month_count.tif` | Counted valid months, uint16 |
| `<label>_by_calendar_month.csv` | National share of drought months and event months per SPEI-6 end month (always all 12 months) |
| `<label>_event_months.csv` | National time series: share of pixels in drought and in an event, per month |

Figures in `results/figures/drought_indicators/`: `<label>_maps.png` (S_event and S_month) and `<label>_by_calendar_month.png`.

Float rasters use nodata = NaN, uint16 rasters 65535, both outside Afghanistan. Each raster carries the settings as tags (threshold, minimum length, counted end months, period).

## How to run

```powershell
C:\Users\enauj\.venvs\afg-drought\Scripts\Activate.ps1
python scripts/04_drought_recurrence_event_share.py                      # all months
python scripts/04_drought_recurrence_event_share.py --end-months 3-6     # Mar–Jun end months
python scripts/04_drought_recurrence_event_share.py --end-months 12-6    # wraps over the year end
python scripts/04_drought_recurrence_event_share.py --threshold -1.0     # threshold sensitivity
```

`--end-months` takes ranges and lists, e.g. `3-6`, `11-5` or `3,4,5,6`.

## Method and decisions

**Definitions** (per pixel, as in the pre-documentation)

- _Valid month:_ SPEI-6 is finite and not nodata.
- _Drought month:_ SPEI-6 ≤ −1.5.
- _Drought event:_ at least 3 consecutive drought months. A non-drought or missing month ends the run. A run still going in Dec 2025 counts.
- _S_month_ = drought months / valid months.
- _S_event_ = months inside events / valid months.

**Event detection.** Events are found with a forward and a backward run-length pass over the full monthly series. The result was checked against the Myanmar script (`SPEI-6_persistent_drought_events.py`): event count, event-month count and longest event are identical for every pixel.

**Season filter.** SPEI-6 for month m covers months m−5 to m, so the filter selects SPEI-6 _end_ months, not the months in which rain falls. Events are always detected on the full, uninterrupted series, so a drought that crosses the season boundary is not cut or shortened. The filter only decides which months are counted:

- S_month and S_event: numerator and denominator use only months whose end month is in the season.
- Event count: events with at least one month in the season.
- Longest event: full length of the longest such event, including months outside the season.

## Results

| Run | Counted months per pixel | S_event mean (range) | S_month mean (range) | Events per pixel mean (range) |
|---|---|---|---|---|
| All months | 360 | 7.3 % (1.1–15.6 %) | 9.9 % (4.4–16.7 %) | 5.3 (1–9) |
| End months Mar–Jun | 120 | 7.9 % (0.0–15.8 %) | 10.1 % (2.5–16.7 %) | 3.7 (0–7) |

- The longest event lasts 14 months in both runs.
- In the Mar–Jun run, 2 pixels have no event.
- For comparison, S_event in Myanmar ranged 1–16 % per pixel, with a mean of 6.4 %.

**Share by end month (all pixels, all years)**

| End month | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Drought months (%) | 8.5 | 7.7 | 8.3 | 11.3 | 10.3 | 10.6 | 11.3 | 10.6 | 11.3 | 10.2 | 10.5 | 8.0 |
| Months in events (%) | 5.1 | 5.2 | 6.0 | 8.4 | 8.3 | 8.9 | 8.6 | 8.4 | 8.8 | 7.9 | 7.3 | 4.9 |

- **Every end month lies above the 6.7 % expected in the baseline.** 1996–2025 was drier than the baseline period, which fits the warming trend noted in the pre-documentation.
- **Dry-season end months (Jul–Nov) do not show a higher drought share nationally** than the spring months. Only Dec–Mar are lower.

**All months vs. Mar–Jun.** The national level hardly changes, but the spatial pattern does:

- The pixel rank correlation of S_event between the two runs is 0.78 (Spearman). Only 57 % of the top-quartile pixels stay in the top quartile.
- With Mar–Jun, the northern rainfed belt (Faryab to Kunduz) and the central highlands rise.
- Badakhshan and the south fall.
- Part of the Badakhshan change comes from the Oct–Nov 2025 drought, whose peak lies outside the Mar–Jun end months.

The season choice therefore matters for the ranking of districts, not for the national level.

## Season filter: agricultural and pastoral calendar

The question is whether to drop dry-season months (roughly Jun–Oct, close to rainless in most of the country). Dry months still matter for livelihoods, for example for herding. The calendar below is compiled mainly from the FEWS NET seasonal calendar (low and high elevation) [7], FEWS NET outlooks and livelihood profiles, FAO GIEWS and AAN. Numbers in brackets refer to the sources at the end.

| Month | Precipitation | Rainfed wheat (_lalmi_) | Irrigated crops | Livestock and pasture | Household lean season |
|---|---|---|---|---|---|
| Jan | Winter wet season (Oct–Mar) [7][8]. About half of annual precipitation falls Jan–Mar, mostly as snow [10] | Winter crop in the ground | Winter wheat in the ground. Snowpack builds; it later feeds irrigation [1][11] | Little or no pasture Oct–Feb [8]. Stored fodder [13]. Kuchi on southern winter pastures Dec–Mar [1] | Lean season: lowlands from late Dec, highlands from Jan [7] |
| Feb | Winter wet season | Spring-wheat land preparation and planting start [7] | as Jan | Little pasture. Body condition lowest Feb–Apr [5] | Lean-season peak Feb–Apr [8] |
| Mar | Changeover to the spring rains (Mar–May) [8]. Snowmelt begins [12] | Spring wheat sown Mar–Apr [3][1]. Mar–May rain decides the rainfed crop [11][5][6] | Snowmelt irrigation starts | Births and milk from mid-Mar. Lowland herds start moving [7] | Peak lean season [7][8] |
| Apr | Spring rains. River flow peaks Apr–Jun [12] | Most sensitive to dry spells. Poor April rain stopped spring sowing in 7 provinces in 2025 [6] | Lowland wheat harvest begins [7][9] | Pasture regrows from early Apr [9]. Rangeland greenness peaks Mar–May in the north [14]. Kuchi reached the highlands by mid-Apr in 2023 [17] | Lean season ends mid- to late Apr [7] |
| May | Last month of the spring rains [8]. In the south the season ends in April [10] | Lowland harvest [4][15] | Wheat harvest, lowlands May–Jun [15][2] | Spring pasture peak in the lowlands; annual grasses dry off quickly [18] | Harvest improves food access |
| Jun | Mostly dry. Highland spring rains to about mid-Jun [7] | Lowland harvest ends | Rice and maize planted Jun–mid-Jul [7] | Herds move to highland summer pastures [7] | Harvest |
| Jul | Dry, except the eastern border zone (monsoon Jul–Aug) [1][10] | Highland harvest mid-Jul to early Oct [7] | Second crops depend on snowmelt water [6][11] | Summer grazing in the highlands [1][17]. Fodder shortage Jul–Sep in drought years [11][6] | — |
| Aug | Dry (except the east) | Spring-wheat harvest [3] | Second-season growing peak [14] | Highland herds start moving down [7] | — |
| Sep | Driest month. Lowest river flow Sep–Oct [12] | Highland harvest; land preparation for winter wheat [7][9] | Rice and maize harvest Sep–Oct [7] | Return migration Sep–mid-Nov [7][17]. Pasture deteriorates; livestock sales Sep–Nov [7] | — |
| Oct | Wet season starts [9] | Rainfed winter wheat sown Oct–Nov in the lowlands [5] | Irrigated winter wheat sown late Oct–early Dec [15] | Pasture limited [8]. Animals sold before winter [1] | — |
| Nov | Wet season. Snow in the highlands Nov–Feb [1] | Sowing continues | Sowing continues | Kuchi move to lowland winter areas [17][19] | Can start early in bad years [4] |
| Dec | Winter precipitation | Sowing window closes [2] | — | Winter pastures and stored fodder | Lean season starts in the lowlands [7][9] |

**Regional differences**

- **South and south-west** (Helmand, Kandahar, Nimroz, Farah)
  - The wet season is shorter, Dec–Apr [10].
  - The Registan rangelands are used mainly in the wet season. Herders leave when the rain-fed ponds dry up [16].
  - Crops there are mostly irrigated [1][7].
- **North and north-west rainfed belt** (Faryab, Jawzjan, Balkh, Sar-e Pul, Samangan, Badghis)
  - This is the main _lalmi_ area.
  - Mar–May rain decides both the crop and the rangeland [11][5][20].
- **North-east** (Badakhshan, Takhar)
  - Spring wheat is grown where frost prevents winter cereals [2][3].
  - The rainy season lasts to mid-Jun, and wheat is harvested in July [1].
- **Central highlands** (Bamyan, Daykundi, Ghor)
  - One crop per year, harvested Jul–Oct [1][7][9].
  - These are the Kuchi summer pastures, used from about mid-Apr to late Sep [17].
- **East** (Nangarhar, Kunar, Laghman, Khost, Paktya)
  - Rainfed crops depend on Mar–May rain and on the Jul–Aug monsoon [1].
  - Irrigated double cropping is common [1].

**Conflicting sources**

- _Share of wheat that is irrigated:_ 85–90 % [5], or rainfed wheat about 25 % of national production [21]. GIEWS calls the winter crop "predominantly irrigated" [2].
- _When rainfed wheat is sown:_ 70–75 % winter-sown according to [5], but mostly spring-sown according to [21][1][6]. Treat it as a mix of autumn sowing in the lowlands and spring sowing in the highlands.

### What this means for the SPEI-6 end months

1. **SPEI-6 ending Apr–May** (windows Nov–Apr, Dec–May) covers the winter and spring precipitation that rainfed wheat and lowland pasture depend on [11][5][20]. Qutbudin et al. (2019) used SPEI-7 ending April for wheat [15].
2. **SPEI-6 ending Jun** (Jan–Jun) adds the late spring rains of the highlands and the north-east, where spring wheat and summer pastures depend on Feb–Jun snow and rain [7][1][12].
3. **SPEI-6 ending Dec–Mar** describes planting conditions and snowpack. Snowpack matters for irrigated wheat, which is the majority of production [5][11]. These end months are optional.
4. **SPEI-6 ending Jul–Nov** covers windows (Feb–Jul to Jun–Nov) made up mostly of rainless months with high evapotranspiration. The anomaly is then driven mainly by heat and evaporation, and by small absolute differences in rain. Summer crops are irrigated by snowmelt, which SPEI does not capture [6]. These end months are the strongest candidates for exclusion. The exception is the east, which gets monsoon rain in Jul–Aug [1].
5. **Herding is not lost by dropping dry-season end months.** Pastoral drought shows its effects in the dry season (fodder shortage Jul–Sep [11][6]), but it is caused by poor pasture growth in Mar–May in the lowlands or Mar–Jun in the highlands. SPEI-6 ending May–Jun measures that cause. SPEI-6 ending in September (Apr–Sep window) mostly measures heat in rainless months.

Points 1–3 follow the sources directly. Points 4 and 5 are our own reasoning from them.

**Not confirmed**

- No published Afghanistan study was found that uses SPEI ending in May for rangeland drought. Point 5 is reasoning, not precedent.
- The cotton calendar and exact Kuchi migration dates beyond [7] and [17] were not found.
- Whether low precipitation totals make the SPEI fit unstable in dry-season windows is untested. Step 03 found no sign of it: values above 3 are rare and not concentrated in the deserts.

### Proposed decision

- **Main run:** end months **Mar–Jun** (`--end-months 3-6`).
- **Sensitivity runs:**
  - All months, the standard definition.
  - Dec–Jun (`--end-months 12-6`), which adds planting and snowpack conditions.
  - Threshold −1.0.
  - Compare district rankings with a Spearman rank correlation once the ADM2 aggregation exists.
- **Framing:** the indicator describes drought in the main growing and pasture season, for rainfed crops and pasture. Summer impacts on herders are captured through the spring window. Note the monsoon-affected east as a limitation.

## Known limitations and to-dos

- Run and compare the Dec–Jun and −1.0 sensitivity cases.
- Aggregate to ADM2 (fractional coverage, exactextract) and compare district rankings between runs.
- With the Mar–Jun filter only 120 months are counted, so S_event in some pixels rests on 1–2 events. Report event counts alongside the shares.
- Monthly binary drought masks (pre-documentation step 3) and national and ADM2 event tables (step 7) are not written yet. `<label>_event_months.csv` is a first national time series.
- Validate the event years against documented droughts and the FAO ASI.
- Period and paths are hard-coded; move them to a shared config later.

## Sources

1. FEWS NET (2011), Livelihoods Zoning "Plus" Activity in Afghanistan (national and zone profiles). https://fews.net/sites/default/files/AF_livelihoods%20descriptions_English.pdf
2. FAO GIEWS Country Brief Afghanistan (15 Sep 2026). https://www.fao.org/giews/countrybrief/country.jsp?code=AFG
3. FAO GIEWS Country Brief Afghanistan, 29 May 2020. https://reliefweb.int/report/afghanistan/giews-country-brief-afghanistan-29-may-2020
4. FEWS NET Analysis Note, November 2025. https://fews.net/asia/afghanistan/fews-net-analysis-note/november-2025
5. FEWS NET Food Security Outlook, February 2024. https://fews.net/middle-east-and-asia/afghanistan/food-security-outlook/february-2024
6. Clark, K. (2025), Another Drought Year for Afghanistan, Afghanistan Analysts Network. https://www.afghanistan-analysts.org/en/wp-content/uploads/sites/2/2025/07/20250725-Drought-FINAL.pdf
7. FEWS NET seasonal calendar, low and high elevation (Annex 3 of the October 2026 Food Security Outlook). https://fews.net/sites/default/files/2026-11/AF-Seasonal-Calendar-Full%281%29%20%281%29.png
8. FEWS NET Food Security Outlook, October 2025. https://fews.net/middle-east-and-asia/afghanistan/food-security-outlook/october-2025
9. FEWS NET Food Security Outlook, October 2026. https://fews.net/asia/afghanistan/food-security-outlook/october-2026
10. University of Nebraska Omaha, CAS, DLM 2: Hydrologic Cycle in Southwest Asia. https://www.unomaha.edu/international-studies-and-programs/center-for-afghanistan-and-regional-studies/academics/transboundary-water-research/DLM2/DLM%202.php
11. FEWS NET / CHC, Afghanistan Agroclimate Monitoring Report, April 2025. https://data.chc.ucsb.edu/experimental/CountryMonitors/Afghanistan/Afghanistan_2025/2025_04_Afghanistan_Report.pdf
12. SDC Watershed Atlas of Afghanistan (only seen via search summary). https://www.cawater-info.net/afghanistan/pdf/afg_wat_atlas_part_1_2.pdf, and Kunduz basin study https://doi.org/10.3390/cli8100102
13. UC Davis Afghan Ag, Cattle (only seen via search snippet). https://afghanag.ucdavis.edu/livestock/livestock/cattle
14. Pervez, Budde & Rowland (2014), Mapping irrigated areas in Afghanistan over the past decade using MODIS NDVI, Remote Sensing of Environment 149. https://gw4a.acaciadata.com/media/Afghanistan/Irrigation%20and%20agriculture/Mapping_irrigated_areas_in_Afghanistan_over_the_past_decade_using_MODIS_NDVI.pdf
15. Qutbudin et al. (2019), Seasonal Drought Pattern Changes Due to Climate Variability: Case Study in Afghanistan, Water 11(5):1096. https://www.mdpi.com/2073-4441/11/5/1096
16. Toderich & Tsukatani (2005), Water/Pasture Assessment of Registan Desert, KIER DP 606. https://www.kier.kyoto-u.ac.jp/wp/wp-content/uploads/2021/05/DP606.pdf
17. Afghanistan Analysts Network (2024), The Pastures of Heaven. https://www.afghanistan-analysts.org/en/reports/political-landscape/the-pastures-of-heaven-an-update-of-kuchi-hazara-disputes-as-spring-approaches/ ; Foschini (2013), AAN (only seen via search summary). https://www.afghanistan-analysts.org/wp-content/uploads/2013/11/20131125_FFoschini-Kuchis.pdf
18. FAO, Transhumant grazing systems in temperate Asia (Afghanistan section). https://www.fao.org/4/Y4856E/y4856e0e.htm
19. ISE (2019), Afghanistan's Nomadic and Semi-Nomadic Kuchi. https://effectivestates.org/wp-content/uploads/2019/02/ISE-CDD-Nomads.pdf
20. FEWS NET Key Message Update, May 2022. https://fews.net/central-asia/afghanistan/key-message-update/may-2022
21. FEWS NET Special Report, 10 Feb 2017. https://fews.net/central-asia/afghanistan/special-report/february-10-2017
22. Shukla et al. (2024), ENSO-based outlook of droughts and agricultural outcomes in Afghanistan, Weather and Climate Extremes 45:100697 (not read in full). https://www.sciencedirect.com/science/article/pii/S2212094724000586
