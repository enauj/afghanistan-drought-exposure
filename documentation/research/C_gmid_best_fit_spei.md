# GMID "best-fit" SPEI – what is fitted and how (2026-12-01, updated 2026-12-03)

## Sources
- Noguera, I., Bulut, B., Chevuturi, A., Barker, L.J., Hannaford, J. (2026). Global Multi-Index Drought (GMID): a multiscalar high-resolution dataset from 1980 to near present. *Scientific Data*. https://doi.org/10.1038/s41597-026-07904-x (open copy: https://nora.nerc.ac.uk/id/eprint/542604/; local PDF in this folder, article in press)
- Dataset: https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b (EIDC; data on CEDA)
- Method paper: Vicente-Serrano, S.M. et al. (2025). An Optimal and Flexible Approach for Drought Quantification Based on Standardised Indices. *Int. J. Climatol.*, e8906. https://doi.org/10.1002/joc.8906
- Code: https://github.com/lcsc/FlexDroughtIndex (R)
- EGU HS blog on GMID (2026-11-19): https://blogs.egu.eu/divisions/hs/2026/11/19/gmid-drought-dataset/

[GMID] marks statements from the GMID paper itself (read 2026-12-03). Points without the mark come from the 2025 method paper and the FlexDroughtIndex code. Where the two disagree, the GMID paper applies to the dataset.

## Dataset in brief
- Indices: SPI, SPEI, EDDI, SEDI, SVPDI
- Time scales: 1–12, 18, 24, 48 months; weekly and monthly; 0.1°; 1980–2024
- Inputs: MSWEP v2.8 (P), GLEAM v4.2a (ET), MSWX-Past (meteorology for AED)
- Two versions of each index:
  - **reference:** one distribution for every case. SPEI uses log-logistic, SPI uses Gamma.
  - **best-fit:** the distribution is chosen for each case.
- Monthly values equal the last of the four weekly steps of each month. [GMID]

## What is fitted (SPEI-6)
1. Per 0.1° pixel, the climatic water balance (P − AED) is summed over 6-month windows.
2. These sums are split by end month, e.g. all windows ending in April.
3. One distribution is fitted to each **pixel × calendar month × time scale**, giving 12 fits per pixel for SPEI-6 monthly.
4. **No regional pooling.** "Fitted to the region" means fitted independently in every pixel, using only that pixel's own history.
5. **Calibration period: 1980–2020** (41 years). [GMID] It matches the historical MSWEP period. Later years (2021 onward) are scored against the 1980–2020 fits, so past values do not change when the dataset is updated. The same period is stored in the `Reference period` attribute of every file.

## How the distribution is chosen
- **Candidates: ten distributions** [GMID]: exponential, Gamma, GEV, generalised logistic (log-logistic), generalised Pareto, generalised normal, log-normal, normal, Pearson III, Weibull. The 2025 paper and the code use only six three-parameter distributions.
- **Selection: Shapiro-Wilk** [GMID]. For each series and time scale, the distribution whose standardised result is most normal is chosen. This settles the AIC-or-Shapiro-Wilk question: the code's `selec_distrib_AIC` is not what GMID used, or GMID used a different setting of the code.
- **Parameter estimation:** L-moments (`lmom` package), per the code; not restated in the GMID paper.
- **Results in the 2025 paper:** Weibull was selected in more than 50% of SPI/SPEI cases globally, with no clear regional pattern.

## From fitted distribution to SPEI value
1. Fit the selected distribution to the pixel's April 6-month sums.
2. Read off the cumulative probability F of this year's value, e.g. F = 0.067.
3. Convert to a standard normal score: SPEI = Φ⁻¹(F). Φ⁻¹(0.067) ≈ −1.50.

With another distribution, the same value could get F = 0.05 (SPEI −1.64) or F = 0.09 (−1.34). At our −1.5 threshold, the choice of distribution decides whether the month counts as a drought month.

## Best-fit vs. reference [GMID]
- Both versions agree closely: correlations near 1 and mean bias near 0 for all time scales and seasons.
- The differences are in the tails. **For SPEI, best-fit gives more extreme negative values than the log-logistic reference.** Vicente-Serrano et al. (2025) argue that log-logistic underestimates the frequency of extreme droughts, so best-fit matches the expected return periods better.
- For our indicator this means more months ≤ −1.5 with best-fit than with reference. Not all of the difference to GDO SPEI-6 (log-logistic) is input data.

## Infinite values and deserts [GMID usage notes]
- **±Inf is kept on purpose.** It marks values "for which there is no solution according to the probability distribution adopted": the value lies outside the range the fitted distribution allows. Bounded distributions such as GEV, Weibull, generalised Pareto and Pearson III have such limits.
  - This can happen in **both** versions.
  - Vicente-Serrano et al. (2025) suggest replacing ±Inf with ±2.88 (a 500-year return period). GMID deliberately leaves the choice to the user.
- **Finite values are not bounded either**: the indices "can theoretically range from −Inf to +Inf".
- **Deserts:** values "should be considered carefully". Drought events may be over- or underestimated, and outliers and missing values occur where no distribution fits well. No mask is provided.
- No layer showing the selected distribution is described.

## Findings from the downloaded files (2026-12-03, `scripts/00_download_gmid_spei.py`)
- Layout on CEDA: one global NetCDF per version, index, scale and year, e.g. `bestfit/monthly/spei/scale_03/best_mon_spei_03_YYYY.nc`. Each file holds 12 monthly steps, is about 41 MB, and has variable `spei` (float64, `_FillValue` −999). Time stamps are month ends, and latitude runs south to north.
- **Best-fit SPEI-3, 2021–2024, inside Afghanistan** (6,583 pixels × 48 months):
  - −inf in 3.0 % and +inf in 1.0 % of pixel-months. 79 % of pixels have at least one ±inf month.
  - Finite values range from −19.8 to +8.2.
  - **−inf is concentrated in the arid south and west**: Zabul, Kandahar, Farah, Nimroz, Herat and Paktika, at 4.5–6 % of months. It also occurs in the northern rainfed belt (Samangan, Balkh, Kunduz, Takhar, 2–3 %).
    - By end month it peaks in Feb–Mar: 8–11 % of pixel-months, i.e. the Dec–Feb and Jan–Mar windows of the dry winters 2021–2023.
  - **+inf is not a desert problem**: it occurs in the central highlands and the east (Maidan Wardak, Kapisa, Parwan, Nuristan, Panjsher, Ghazni; 3–4 %), mainly in Apr–Jun (wet spring 2024).
  - The −inf map shows **straight vertical and horizontal stripes** in Kandahar and Helmand (around 65.5° E, 31.6° N). Real droughts don't follow grid lines, so these look like artefacts, from the input data or from the per-pixel choice of distribution.
- **Answer to "is it the best fit failing in hyper-arid areas?":** partly.
  - −inf is most frequent in the arid south-west and in dry winter windows, consistent with the desert caveat. But it also occurs in the north.
  - +inf is a fit-bounds issue in the wetter highlands.
  - Whether best-fit is the cause, rather than the input data, can only be told by comparing with the reference version for the same years.
- **Impact on the drought indicator:** for counting months ≤ −1.5, −inf vs. −2.88 makes no difference; both count as drought. What matters is whether the −inf months in arid pixels are real droughts or fit artefacts. That decides whether arid pixels get inflated S_event values.

## Full period and reference comparison (2026-12-03)

Data: GMID best-fit SPEI-3 and SPEI-6, 1995–2024, plus the reference version for 2021–2024. Aridity classes come from Global AI v3.1, averaged to 0.1° (hyper-arid < 0.03, arid < 0.2, semi-arid < 0.5, dry sub-humid < 0.65). Values are mean per-pixel shares of months inside Afghanistan (6,583 pixels). Drought means SPEI ≤ −1.5, with −inf counted as drought.

| Aridity class | Pixels | SPEI-3: −inf | SPEI-3: +inf | SPEI-3: drought | SPEI-6: −inf | SPEI-6: +inf | SPEI-6: drought |
|---|---|---|---|---|---|---|---|
| hyper-arid | 532 | 1.2 % | 0.1 % | 9.8 % | 1.2 % | 0.1 % | 11.3 % |
| arid | 3,043 | 1.0 % | 0.2 % | 10.1 % | 1.2 % | 0.2 % | 11.3 % |
| semi-arid | 2,239 | 0.6 % | 0.2 % | 10.3 % | 0.6 % | 0.2 % | 10.8 % |
| dry sub-humid | 287 | 0.7 % | 0.4 % | 8.8 % | 0.7 % | 0.4 % | 9.1 % |
| humid | 482 | 0.6 % | 0.3 % | 9.3 % | 0.9 % | 0.4 % | 9.8 % |
| **all** | 6,583 | 0.85 % | 0.23 % | 10.0 % | 0.97 % | 0.22 % | 10.9 % |

- **−inf follows drought years.** Yearly −inf counts peak in 2000–2002, 2004, 2006, 2008, 2017–2018 and 2021–2024. They are highest in 2021 (about 9,800 cells in the bbox for both scales), then 2023 and 2018.
  - The worst droughts fall outside the range the fitted distribution allows.
  - After the 1980–2020 calibration period (2021–2024) this happens 3–4× more often than over the full period.
- **Best-fit vs. reference, 2021–2024:**
  - ±inf: SPEI-3 4.0 % vs 0.1 %; SPEI-6 4.6 % vs 0.03 %.
  - Drought share: SPEI-3 15.65 % vs 15.64 %; SPEI-6 19.91 % vs 19.95 %.
  - **The ±inf values come from the best-fit distribution choice, but they do not change which months count as drought.** Best-fit −inf months are months the reference version also scores ≤ −1.5.
- **No desert effect in the drought share.**
  - SPEI-3 is flat across aridity classes.
  - SPEI-6 is about 1.5–2 percentage points higher in hyper-arid and arid pixels than in sub-humid ones. That gradient is smooth and also contains the west (Herat) hotspot seen in GDO, so it is not a desert-pixel artefact.
- **Spatial artefacts:** over 30 years the drought-share maps are smooth apart from faint blocks of about 0.5–1°, probably from coarser input data. The sharp stripes are only in the ±inf maps of 2021–2024.

## Practical implications for the drought indicator
- **Use one version consistently, and state which** (planned: best-fit).
- **±inf rule in the clipping step:** −inf → −2.88 (counts as drought; follows Vicente-Serrano et al. 2025), +inf → +2.88. Log both per pixel and month as a QA layer, as in GDO step 01.
- **Check against the reference version** for a few years (`--version reference`). Compare the ±inf frequency and S_month per pixel. If arid pixels have much higher S_month with best-fit only, flag or mask them.
- **Hyper-arid pixels: no mask and no flag (decision 2026-12-03).** For SPEI-3 1995–2024 the drought-month share is 9–10 % in every aridity class (Global AI v3.1), and ±inf is not concentrated in the deserts. A mask would remove 8 % of pixels without fixing anything. If needed later, the aridity data is in `data/input/aridity/ai_v31_yr_AFG.tif` (step 00b).
- **Myanmar and GDO comparison:** GDO SPEI-6 uses a single distribution (log-logistic). GMID best-fit vs. GDO differences therefore partly come from the method, not only from the input data.

## Open points
- ~~Selection criterion: AIC or Shapiro-Wilk?~~ Shapiro-Wilk, ten candidates (GMID paper).
- ~~Calibration period.~~ 1980–2020 (GMID paper and file attributes).
- ~~GMID's guidance on ±inf.~~ Kept on purpose; ±2.88 replacement suggested by Vicente-Serrano et al. (2025), user's choice.
- Reference vs. best-fit ±inf frequency and S_month over Afghanistan (to test).
- Cause of the stripes in the −inf map in Kandahar and Helmand (input data or fit?).
- Whether a selected-distribution layer exists (not mentioned in the paper).
