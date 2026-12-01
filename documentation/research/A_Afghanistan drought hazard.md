---
tags:
  - HeiGIT
  - GIS
  - afghanistan
  - SPEI-12
Project: HeiGIT
Course / Topic: Afghanistan Risk Assessment
---
## Overview

HeiGIT will be conducting a quick risk assessment before the end of the year for the Welthungerhilfe for Afghanistan. We did the risk assessment analysis for the Myanmar EprEP workshop earlier this year and my task is to [[Drought indicator using SPEI|calculate the drought hazard]] in the same way as I did for the [[Myanmar EPReP Workshop]].

- [[Predocumentation_Afghanistan_drought]]
- [[Afghanistan Drought Exposure Index Feasibility Review]]
- [[Dataset review approach - HeiGIT Risk Assessment]] - this could also be interesting for more projects and data scrambles.

## Open questions

- [ ] there is the combined drought index, which looks at precipitation, soil moisture and vegetation greeness. so two more important layers to measure drought impact but i only goes back 10 years. (see [[Claudes CDI and alternatives comparison]])
- [ ] it could be possible to rebuild the ASI on adm2 level using FAO's pixel data. is that maybe better?
	- needs the ASIS raster layers with 1km resolution from FAO
	- needs crop mask (probably for each year??)
- [ ] historical agricultural drought frequency raster made by the FAO?

## Plan

- get the SPEI-6 for the last 30 years from Copernicus
- clip all SPEI-6 to country boundary
- create drought recurrence layer 
- create indicator per admin boundary


## Notes
### Drought

- Drought is a slow-onset hazard characterized by a prolonged period of below-average water availability resulting from deficits in precipitation, high temperatures, and increased evapotranspiration. 
- Because drought develops gradually and can persist over extended periods, its impacts often accumulate over time and affect large populations. 
- Can reduce crop production, water availability, livelihoods, and food security
### SPEI-6

- SPEI-6 is the Standardized Precipitation- Evapotranspiration Index calculated over a six-month accumulation period. It measures drought conditions based on the balance between precipitation and atmospheric water demand, making it useful for identifying medium-term, agriculture-relevant drought stress. 
- Lower values indicate drier-than-normal conditions, with values below -1.5 representing severe drought.
- SPEI-6 timescale is long enough to reflect sustained moisture stress affecting crops, soil moisture, and growing-season conditions, while remaining sensitive to drought developments within different agricultural seasons.
- To identify the regions exposed to recurring droughts, we analysed the SPEI-6 values over a period of 30 years between 1996 and 2025. 
- A drought event was defined as 3 consecutive months with an SPEI-6 below -1.5
---
 ![[Pasted image 20261130115107.png]]


