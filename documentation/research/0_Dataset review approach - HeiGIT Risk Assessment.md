---
tags:
  - geodata
  - datascience
  - GIS
  - HeiGIT
  - Humanitarian
Project: HeiGIT
---
*Probably generated with Claude by Alec*
# Dataset review approach – Afghanistan flood & drought risk assessment
26 Nov 2026 · @Unlicensed user
## Overview

We review every dataset in the [Dataset Catalogue](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit) dataset first, in two steps. Step 1 is a fitness check: can we use the dataset at all for a district-level flood and drought risk assessment? Step 2 sorts the datasets that passed into groups of comparable datasets and selects one per group where there is a choice. Data gaps are identified after this first round.

Status: version 1.2, 26 November 2026. Reviews are done in the [Review step 1](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1001) and [Comparison groups](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1004) tabs of the catalogue; [Review step 2](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1003) shows the passed datasets side by side.

## At a glance

|              | **Step 1: fitness check**                                                                                                          | **Step 2: comparison**                                                                       |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| **Question** | Can we use this dataset at all?                                                                                                    | Which of the comparable datasets do we take?                                                 |
| **Datasets** | Every dataset in the catalogue                                                                                                     | Those that passed Step 1 (Usable, Usable with caveats or Fallback)                           |
| **How**      | Five gates in order (access, relevance, resolution, coverage, time fit), then three grades (credibility, completeness, conformity) | Sort them into comparison groups; where a group has two or more, compare them and select one |
| **Result**   | An outcome class from a fixed rule: Usable, Usable with caveats, Fallback, Validation only, Pending or Not usable                  | One selected dataset per group                                                               |

**Gaps come last:** after the first round, we check which indicators no usable dataset can feed and collect data for those.
## How to review

Reviews run in four tabs of the [Dataset Catalogue](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit). The top rows of the review tabs are worked examples, marked "(example)" and shaded yellow.

**Step 1 in **[**Review step 1**](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1001), one row per catalogue dataset. Grey columns come from the Datasets tab; edit them there.

1. Fill in reviewer, Measures, reference period, time sensitivity and districts covered.
2. Go through the five gates from left to right and stop at the first Fail.
3. If no gate fails, set the three grades. The outcome class and flags fill in automatically.
4. Write a one-line reason for any Fail, Fallback, Validation only or grade of 1.
5. If the dataset passed, pick its comparison group from the dropdown.

**Step 2 in **[**Review step 2**](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1003)** and **[**Comparison groups**](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1004)

1. Review step 2 fills itself with the passed datasets, sorted by group and side by side. **Nothing is typed there.**
2. Where a group has two or more datasets, compare them and record the choice in Comparison groups: Selected, optionally Used with it, and a one-line reason.
3. A missing group is first added at the bottom of the Comparison groups list, so the spelling stays the same.

**Checks in **[**Review settings**](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit#gid=1002)**:** counts per class, catalogue datasets that still need a row in Review step 1, and passed datasets without a group. It also holds the dropdown wording and the time sensitivity windows.

## Detailed explanation of classes and checks

### Step 1: gates
Step 1 asks whether a dataset can be used at all, independent of a specific indicator. The five gates are checked in order, cheapest first, and the review stops at the first fail. "Unknown" is allowed at every gate and means pending, not fail.

| Gate                   | Question                                                                                            | Pass                                                   | Fallback                                                                          | Fail                               | Notes and examples                                                                                                                                                                                                                                                                                                                                            |
| ---------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------ | --------------------------------------------------------------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Access & use rights | Can we get it within the project, and may we publish district results derived from it?              | Obtainable (paid within budget counts) and publishable | Internal use only                                                                 | Not obtainable                     | Meta RWI (AF-019): Afghanistan is not in the public release                                                                                                                                                                                                                                                                                                   |
| 1. Relevance           | Does it fit flood or drought risk: hazard, exposure, vulnerability or coping capacity?              | Yes                                                    | –                                                                                 | No                                 | Doubtful cases stay unknown until the team decides                                                                                                                                                                                                                                                                                                            |
| 1. Valid resolution    | At what level are values observed or representative?                                                | Adm2 or finer                                          | Adm1 (province) only; Step 2 decides whether that is good enough within its group | Coarser                            | Surveys: the sampling level counts (WoAA 2022 is representative at province level). Modelled data: the output level counts and the anchor level goes into Credibility (Kummu GDP: national; Sherman HDI: 8 regions). Grids: small districts need several cells; ERA5 at 0.25° gives an average district 2.5 cells and Nangarhar's districts about half a cell |
| 1. Coverage            | What share of the 401 districts has values, and where are the gaps?                                 | 90% or more                                            | 50–90%, or whole provinces missing                                                | –                                  | Under 50%, or site- or event-specific: validation only. B1 2024 (AF-022): 76%, six provinces missing                                                                                                                                                                                                                                                          |
| 1. Time fit            | Does the reference period fall within the window for the dataset's time sensitivity (next section)? | Yes                                                    | Older, but the spatial pattern is likely stable                                   | Older, and the pattern has changed | Reference period = when the data describes reality, not the release date; for models, the age of the inputs. WorldPop R2025A was released in 2025 but redistributes old inputs                                                                                                                                                                                |

### Step 1: time sensitivity

Gate 5 judges a dataset's age against how fast the thing it measures changes. The reviewer sets the time sensitivity in Review step 1; the windows follow Afghanistan's structural break in August 2021.

| Time sensitivity | Examples                                                                | Passes gate 5 if the reference period is      |
| ---------------- | ----------------------------------------------------------------------- | --------------------------------------------- |
| Static           | Terrain, soils, river network, climate baseline, records of past events | Any date; hazard series need 30 years or more |
| Slow             | Built-up area, land cover, cropland, irrigation, infrastructure         | No more than 5 years old                      |
| Fast             | Population, displacement, poverty, food security, services, conflict    | After August 2021                             |

A dataset with several variables is judged by its most promising one, named in the review reason. BMA Round 16 (AF-026) is too old for current IDP presence, but it is our only district-level record of disaster displacement 2012–2022, so it passes as a record of past events. Finer questions of recency, such as whether displacement data predates the 2025 return wave, belong to Step 2. ISO/IEC 25012 defines currentness the same way, as data "of the right age in a specific context of use".
### Step 1: grades
Datasets that get through the gates receive three grades. One grade of 1 is a caveat; two make the dataset a fallback.

| Grade                                                    | 3 (good)                                                                              | 2 (acceptable)                                             | 1 (weak)                                                                                                      |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| Credibility: how the values were produced                | Observed or enumerated; survey representative at the level used; validated EO product | Key informants; documented model anchored at adm1 or finer | Model anchored at national or regional level; non-representative sample; heavy imputation; thin documentation |
| Completeness & consistency: within the covered districts | No gaps, one method and period                                                        | Scattered blanks, minor differences between rounds         | Many blanks, or method or period varies by region                                                             |
| Conformity: error added on the way to the OCHA P-codes   | OCHA P-codes, minor fixes only (e.g. Khulm, AF2110 vs AF2008)                         | Grid, points or finer polygons via zonal statistics        | Another boundary set (Kummu GDP: GADM, 328 units), names only, non-admin zones                                |
  
Processing effort stays in the catalogue's Effort column, and access or licence questions belong to gate 1 rather than to Effort.
### Outcome classes

A fixed rule turns gates and grades into one of six classes; the first rule that matches wins.

| Order | Class               | Rule                                                    | What it means                                                             |
| ----- | ------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------- |
| 1     | Not usable          | Any gate fails                                          | Out, with a reason code: ACCESS, RELEVANCE, RESOLUTION, COVERAGE or TIME  |
| 2     | Pending             | Any gate is unknown                                     | Follow up: access request, microdata check, or a team decision on a proxy |
| 3     | Validation only     | Coverage under 50%, or site- or event-specific          | Kept to validate models or for case studies, not as an indicator          |
| 4     | Fallback            | A gate passed via its fallback rule, or two grades of 1 | Used only if nothing better exists                                        |
| 5     | Usable with caveats | One grade of 1                                          | Usable, with the caveat recorded                                          |
| 6     | Usable              | All gates pass, no grade of 1                           | Usable as it is                                                           |

### Step 2: comparison groups

Step 2 sorts the datasets that passed Step 1 into groups of comparable datasets and selects one per group where there is a choice. A group holds datasets that measure the same thing, or a close substitute, so that one could replace another. Groups are by dataset, not by indicator. The Comparison groups tab starts with 25 draft groups covering all 74 catalogue datasets, to check once Step 1 is done.
1. When a dataset passes Step 1, the reviewer picks its comparison group in Review step 1 from the shared list. One group per dataset, chosen by its main variable (see Measures). A dataset with nothing comparable gets a group of its own; a new group is first added to the list, so the spelling stays the same.
2. Review step 2 lists every passed dataset automatically, sorted by group, with resolution, coverage, reference period and grades side by side.
3. A group with one passed dataset needs no comparison.
4. With two or more, compare them on their grades and on what matters for this kind of data, such as the national total a population grid is scaled to, or whether displacement figures include the 2025 returns.
5. Record the choice once per group in the Comparison groups tab, not in Review step 2: Selected (column E), optionally Used with it (column F), and a one-line Reason (column G). Review step 2 then marks each dataset as selected, used with selected or not selected.
6. Check consistency with the other selected inputs, for example one population baseline across the whole model.

Nothing can be typed in Review step 2 because the tab is built by a formula: an entry next to it would move to the wrong dataset as soon as another dataset passes Step 1. The choice is therefore stored on the group's row, which never moves.

Selected is the choice within a group; whether the variable goes into the risk model is decided later, when the model is built. Daily versus annual night lights (AF-009, AF-010) is a typical choice: both are usable, and the annual composite is easier to work with. In the worked example, B1 2024 (AF-022) passes the Step 1 time gate but predates the 2025 return wave, so ACVA (AF-021) is selected.

**Example: population grids.** The decisive attributes are residential versus ambient population (LandScan is ambient), the national total a grid is scaled to (NSIA 37.2 M, UN WPP 45.0 M, humanitarian baselines about 49 M, a difference of up to about 30% in exposed population), whether the inputs reflect the 2023–25 returns (none of the grids do), resolution, and uncertainty layers (LandScan Mosaic has one). The likely answer is a combination: the best grid's distribution within districts, rescaled to the HNRP or ACVA district totals that include the returns. A quick test is to sum each grid per district and compare it with those totals.

## Why this design

The review starts from the data we have, keeps hard knockouts apart from softer judgements, and compares only where there is a choice to make.

- **Dataset first.** The catalogue exists before the indicator list. It is faster to see what is usable at all, then which indicators the usable data supports, and only then where the gaps are. The Red Cross Red Crescent emergency needs assessment works in the same order: existing data first, then gaps, then targeted collection.
- **A fitness check, not a verdict per indicator.** Step 1 asks whether a dataset meets the minimum for a district-level risk assessment. Questions that depend on the use move to Step 2: is adm1 good enough, is it recent enough, which dataset in a group is best.
- **Time judged by what the data measures.** Terrain from 2000 is still valid; population from 2019 is not. The reviewer sets each dataset's time sensitivity, and gate 5 applies the matching window.
- **Gates and grades.** Most criteria have a hard floor and a softer range above it. Gates test the floor; grades rate the range.
- **No weighted score.** A total lets a strength hide a fatal flaw (good currentness can mask 60% coverage), its weights are hard to defend, ratings of 1 to 3 do not add up meaningfully, and small differences invite arguments about decimals. A class from a fixed rule can be explained in one sentence. The grades stay as a profile for Step 2.
- **Grouping before choosing.** Whether a dataset beats another depends on what else we have, so it is judged in Step 2 among datasets that measure the same thing. Groups are by dataset, not by indicator, because the indicator list comes later. A shared group list keeps the names consistent, and a group with one dataset needs no comparison.

## Open decisions

- Thresholds: 90% and 50% coverage, the 10 km rule for grids, the 5-year window for slow-changing data (to calibrate in the pilot)
- Reference boundary set: which version of the 401-district OCHA P-codes, and whether Khulm is AF2110 or AF2008; HDX mentions newer COD boundaries
- Where adm1 data is acceptable, decided per comparison group in Step 2
- The draft comparison groups: check them once Step 1 is done
- Indicator list for the gap check after the first round, starting from the "Indicators wanted" in the category briefs, and which comparison groups can feed each indicator
## References

- [INFORM Subnational Guidance v2 (JRC, 2019)](https://drmkc.jrc.ec.europa.eu/inform-index/Portals/0/InfoRM/Subnational/INFORM%20Subnational%20Guidance%20v2%20March2019.pdf): indicator criteria (p. 36), data from open, reliable and verifiable sources (p. 27), under 10% missing values after imputation (p. 38)
- [INFORM Annual Report 2017](https://drmkc.jrc.ec.europa.eu/inform-index/Portals/0/InfoRM/Publications/INFORM%20Annual%20Report%202017.pdf): Reliability Index from 0 to 10, based on missing data, out-of-date data and conflict status
- ISO/IEC 25012 data quality model, definition of currentness as quoted in [Unfolding Data Quality Dimensions in Practice (arXiv 2507.17507)](https://arxiv.org/pdf/2507.17507)
- [Dataset Catalogue](https://docs.google.com/spreadsheets/d/1duxM0v3HxkU4b1Ne9odohs-Knf-dIrMNSWyhVYjLoW8/edit), with the Review step 1, Review step 2 and Review settings tabs