# GMID drought-month share: SPEI-3 by season and SPEI-6 all months

4 Dec 2026 · WIP

Scripts: [`SPEI-3/01_clip_spei3_gmid.py`](../../scripts/SPEI-3/01_clip_spei3_gmid.py) (clip, `--scale 3` or `6`), [`SPEI-3/02_drought_month_share.py`](../../scripts/SPEI-3/02_drought_month_share.py) (indicator and figures)

## What the analysis does

For every 0.1° pixel of Afghanistan, it counts how often there was a severe drought between 1995 and 2024.

- **Data:** GMID best-fit SPEI-3 and SPEI-6, monthly, 0.1°, calibrated 1980–2020 (Noguera et al. 2026). −inf and +inf are set to −2.88 and +2.88 (see [SPEI-3 step 01](SPEI-3_01_clip_spei3_gmid.md)).
- **Drought month:** SPEI ≤ −1.5 (severe drought).
- **No event rule.** Unlike the GDO SPEI-6 run, there is no minimum of 3 consecutive months. A single SPEI-3 or SPEI-6 value already sums the water balance of 3 or 6 months.
- **Drought-month share, S_month:** the counted drought months divided by all counted months, in percent. In a normal climate it would be about 6.7 % (P(Z ≤ −1.5)).
- **Per year:** the national share of counted pixel-months in drought. This is the chart that is compared with reported droughts below.

## Why filter by end month

Each monthly SPEI value covers a window that **ends** in that month. SPEI-3 for May covers March–May; SPEI-6 for May covers December–May. Choosing end months therefore chooses which windows are counted.

![FEWS NET seasonal calendar for a typical year, Afghanistan](../figures/FEWSNET_AFG_seasonal_calendar_2024.png)

*Seasonal calendar for a typical year, Afghanistan. Source: FEWS NET, [Food Security Outlook Oct 2024](https://fews.net/asia/afghanistan/food-security-outlook/october-2024).*

- **Wet season, Oct–May.** FEWS NET gives precipitation as Oct–May, mostly Jan–May. The calendar shows winter rains Jan–Mar and spring rains Mar–May, reaching into June at high elevation. These rains and snow decide the rainfed wheat harvest (May–Aug, depending on elevation), spring pasture and the snowmelt for irrigation.
- **Dry season, Jun–Sep.** It hardly rains. SPEI over these months is driven mainly by heat and evaporation, and by very small absolute differences in rain. Summer crops are irrigated with snowmelt, which SPEI does not capture.

Two filters follow from this. The **wet** filter keeps only windows that lie entirely in the wet season. The **no-dry** filter keeps every window except those that are mostly dry months.

| Run        | Rule                                                  | SPEI-3 end months (windows) | SPEI-6 end months (windows) |
|------------|-------------------------------------------------------|-----------------------------|-----------------------------|
| **wet**    | window entirely in Oct–May                            | Dec–May (Oct–Dec … Mar–May) | Mar–May (Oct–Mar … Dec–May) |
| **no-dry** | drop windows with more than half dry months (Jun–Sep) | Nov–Jun (Sep–Nov … Apr–Jun) | Dec–Aug (Jul–Dec … Mar–Aug) |
| **all**    | every month                                           | —                           | Jan–Dec                     |

- **Main runs:** SPEI-3 wet (agricultural drought in the wet season) and SPEI-6 all months.
- **The no-dry runs are a sensitivity check.** They give nearly the same map as the main runs: Spearman 0.95 for SPEI-3 wet vs no-dry, and 0.94 for SPEI-6 all vs no-dry.
- **If the wet season is taken as Oct–Apr instead of Oct–May,** the SPEI-3 wet run becomes Dec–Apr. May is kept here because the spring rains (Mar–May) matter most for rainfed wheat and pasture.
- **A wrapping season belongs to the year of its last month.** For example, Dec 2017–May 2018 counts as 2018, which is also the harvest year.

## Results

| Run                    | Mean S_month (range) | Five driest years (national share)                              |
|------------------------|----------------------|-----------------------------------------------------------------|
| SPEI-3 wet, Dec–May    | 11.9 % (2.2–22.2 %)  | 2000 (39 %), 2021 (39 %), 2018 (37 %), 2004 (31 %), 2022 (27 %) |
| SPEI-3 no-dry, Nov–Jun | 10.9 % (2.9–19.2 %)  | 2000, 2021, 2018, 2001, 2004                                    |
| SPEI-6 all months      | 10.9 % (1.7–18.6 %)  | 2021 (39 %), 2000 (38 %), 2018 (38 %), 2001 (33 %), 2004 (23 %) |
| SPEI-6 no-dry, Dec–Aug | 11.8 % (2.2–20.4 %)  | 2018, 2000, 2021, 2001, 2004                                    |

- **All runs are above the 6.7 % expected** for a stable climate, so 1995–2024 was drier than the 1980–2020 baseline.
- **Highest province means:** the north-west and west (Badghis, Faryab, Herat), the central highlands (Ghor, Daykundi) and, in SPEI-6, the north (Kunduz, Balkh). They lie at 12–14 %.
- **Lowest province means:** Badakhshan and the east and south-east (Paktika, Kabul, Logar, Kapisa), at 7.5–11 %.
- **SPEI-3 wet and SPEI-6 all rank pixels in a similar order** (Spearman 0.73).

![SPEI-3 wet season, map](../../results/figures/GMID/SPEI-3/SPEI-3_wet_end_12-05_below_-1.5_maps.png)

![SPEI-3 wet season, per year](../../results/figures/GMID/SPEI-3/SPEI-3_wet_end_12-05_below_-1.5_by_year.png)

![SPEI-6 all months, map](../../results/figures/GMID/SPEI-6/SPEI-6_all_months_below_-1.5_maps.png)

![SPEI-6 all months, per year](../../results/figures/GMID/SPEI-6/SPEI-6_all_months_below_-1.5_by_year.png)

The no-dry runs and the charts by end month are in [results/figures/GMID/](../../results/figures/GMID/).

## Check against reported droughts

Reported droughts were compiled from FAO GIEWS country briefs, OCHA/ReliefWeb appeals and FEWS NET (web research, 4 Dec 2026; 2006 spot-checked). The table shows the national share of counted pixel-months in drought.

| Year       | Reported                                                                                   | SPEI-3 wet | SPEI-6 all |
|------------|--------------------------------------------------------------------------------------------|------------|------------|
| 1997, 1998 | Good / wet years, large harvests                                                           | 9 %, 0 %   | 3 %, 4 %   |
| 1999       | Moderate: mild winter, low snow, cereals −15 %                                             | **19 %**   | 9 %        |
| 2000       | **Severe, nationwide**: cereals −44 %, rainfed crop failed                                 | **39 %**   | **38 %**   |
| 2001       | **Severe, nationwide**: third drought year                                                 | **27 %**   | **33 %**   |
| 2002       | Moderate: national recovery, drought continued in south and west                           | 10 %       | 14 %       |
| 2003       | Good: record harvest                                                                       | 1 %        | 3 %        |
| 2004       | **Severe, regional** (south, south-west, west): cereals −43 %                              | **31 %**   | **23 %**   |
| 2005       | Good                                                                                       | 0 %        | 1 %        |
| 2006       | **Severe, regional** (north, north-west): Apr–May rain failed, up to 2.5 M people affected | 4 %        | 9 %        |
| 2007       | Good                                                                                       | 0 %        | 2 %        |
| 2008       | **Severe, nationwide**: low rain and snow 2007/08, wheat −40 %                             | **17 %**   | **18 %**   |
| 2009, 2010 | Good                                                                                       | 0 %, 2 %   | 1 %, 2 %   |
| 2011       | **Severe, regional** (14 provinces, north, north-east, west): wheat −28 %                  | **24 %**   | 14 %       |
| 2012–2015  | Good or normal                                                                             | ≤ 3 %      | ≤ 5 %      |
| 2016       | Minor: local autumn dry spell                                                              | 11 %       | 2 %        |
| 2017       | Moderate: dry autumn 2016, north and north-east                                            | 9 %        | **19 %**   |
| 2018       | **Severe, nationwide**: very low snowpack, 2.2 M affected, about 275,000 displaced         | **37 %**   | **38 %**   |
| 2019       | Good: above-average harvest                                                                | 9 %        | 4 %        |
| 2020       | Good, deficits in the north                                                                | 1 %        | 2 %        |
| 2021       | **Severe, nationwide**: La Niña, drought declared 22 Jun 2021                              | **39 %**   | **39 %**   |
| 2022       | **Severe**, second year, worst in the northern rainfed areas                               | **27 %**   | **16 %**   |
| 2023       | Moderate: below-average precipitation and snow                                             | 12 %       | **15 %**   |
| 2024       | Local: Oct–Jan deficit in the north-west                                                   | 14 %       | 9 %        |

Bold shares: at least 15 %, more than twice the expected 6.7 %. The 15 % line was chosen after looking at the results, so it is only an illustration.

- **SPEI-3 wet matches the record well.**
  - Every year at or above 15 % is a reported drought: 1999–2001, 2004, 2008, 2011, 2018, 2021 and 2022.
  - Every reported severe drought passes 15 %, except 2006.
  - Every reported good year stays below 10 %.
- **SPEI-6 all months also matches the big droughts.**
  - It also flags 2017 and 2023, which were reported as moderate.
  - 2011 and 2022 come out weaker than in SPEI-3, because the summer and autumn months dilute the wet-season deficit.
- **2006 is the one miss.** The drought was caused by too little rain in April–May, mainly in the north and north-west.
  - In SPEI-6 it appears regionally: Herat 35 %, Badghis and Faryab 23 % of months.
  - In SPEI-3 it barely appears (Faryab 7 %, Herat 8 %).
  - A short, regional spring drought is diluted in a national share.
- **The regions also fit:**
  - 2008: highest SPEI-3 shares in Badghis, Kunduz, Faryab and Herat (37–46 %).
  - 2011: Panjsher, Nuristan, Kunduz, Takhar and Faryab (38–47 %).
- **Caveat:** reported severity often comes from harvest size, which also depends on irrigation from snowmelt, pests, inputs and the area planted. Years compared with SPEI should therefore be read as indicative.

Sources: [FAO GIEWS country brief archive](https://www.fao.org/giews/countrybrief/country/AFG/pdf_archive/AFG_Archive.pdf), [FAO crop and food supply assessments 2000](https://www.fao.org/4/x7449e/x7449e00.htm) and [2004](https://www.fao.org/4/j2969e/pays/afg.htm), [UN News, 2006 drought appeal](https://news.un.org/en/story/2006/07/186782), [ReliefWeb, 2011 appeal](https://m.reliefweb.int/report/450638/afghanistan/humanitarian-community-launches-appeal-afghanistan-drought-response-us-142), [ReliefWeb, 2018 drought](https://reliefweb.int/disaster/dr-2018-000052-afg), [FEWS NET seasonal monitor, May 2022](https://fews.net/central-asia/afghanistan/seasonal-monitor/may-2022), [USDA FAS, 2008](https://ipad.fas.usda.gov/highlights/2008/12/Afghanistan/).

## Open points

- **Validate at province or district level,** not only nationally. Regional droughts such as 2006 and 2011 are diluted in the national share.
- **The east** (Nangarhar, Kunar, Khost) gets monsoon rain in Jul–Aug, which the national dry-season definition ignores.
- **Irrigated areas** depend on upstream snowmelt, which local SPEI does not measure.

## Outputs

| Path                                          | Content                                                                                        |
|-----------------------------------------------|------------------------------------------------------------------------------------------------|
| `data/interim/SPEI-<3/6>_GMID_AFG_clipped/`   | Clipped monthly GMID SPEI rasters                                                              |
| `data/interim/SPEI-<3/6>_indicators/<label>/` | S_month, drought-month and valid-month counts (GeoTIFF), tables by year and by end month (CSV) |
| `results/figures/GMID/SPEI-<3/6>/`            | Map, chart per year (with reported droughts) and chart by end month for each run               |

```powershell
python scripts/SPEI-3/01_clip_spei3_gmid.py
python scripts/SPEI-3/01_clip_spei3_gmid.py --scale 6
python scripts/SPEI-3/02_drought_month_share.py --season wet
python scripts/SPEI-3/02_drought_month_share.py --season no-dry
python scripts/SPEI-3/02_drought_month_share.py --scale 6 --season all
python scripts/SPEI-3/02_drought_month_share.py --scale 6 --season no-dry
```
