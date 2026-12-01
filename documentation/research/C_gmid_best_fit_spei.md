# GMID "best-fit" SPEI – what is fitted and how (2026-12-01)

## Sources
- Noguera, I., Bulut, B., Chevuturi, A., Barker, L.J., Hannaford, J. (2026). Global Multi-Index Drought (GMID): a multiscalar high-resolution dataset from 1980 to near present. *Scientific Data*. https://doi.org/10.1038/s41597-026-07904-x (open copy: https://nora.nerc.ac.uk/id/eprint/542604/)
- Dataset: https://doi.org/10.5285/f5ce92b0-03e8-4719-82ff-c62e6ebe927b (EIDC; data on CEDA)
- Method paper: Vicente-Serrano, S.M. et al. (2025). An Optimal and Flexible Approach for Drought Quantification Based on Standardised Indices. *Int. J. Climatol.*, e8906. https://doi.org/10.1002/joc.8906
- Code: https://github.com/lcsc/FlexDroughtIndex (R)
- EGU HS blog on GMID (2026-11-19): https://blogs.egu.eu/divisions/hs/2026/11/19/gmid-drought-dataset/

Caveat: the full GMID paper (Methods) could not be read. GMID-specific points come from the dataset record, the EGU blog, the 2025 method paper and the FlexDroughtIndex code.

## Dataset in brief
- Indices: SPI, SPEI, EDDI, SEDI, SVPDI
- Time scales: 1–12, 18, 24, 48 months; weekly and monthly; 0.1°; 1980–2024
- Inputs: MSWEP v2.8 (P), GLEAM v4.2a (ET), MSWX-Past (meteorology for AED)
- Two versions of each index:
  - **reference:** one distribution for every case. SPEI uses log-logistic, SPI uses Gamma.
  - **best-fit:** the distribution is chosen for each case.

## What is fitted (SPEI-6)
1. Per 0.1° pixel, the climatic water balance (P − AED) is summed over 6-month windows.
2. These sums are split by end month, e.g. all windows ending in April from 1980 to 2024, about 45 values.
3. One distribution is fitted to each **pixel × calendar month × time scale**, giving 12 fits per pixel for SPEI-6 monthly. For the weekly data, presumably one fit per week of the year; not confirmed.
4. **No regional pooling.** "Fitted to the region" means fitted independently in every pixel, using only that pixel's own history.
5. **Calibration period:** set in the code by `ref.start` / `ref.end`. The value GMID used is not confirmed, probably the full 1980–2024.

## How the distribution is chosen
- **Candidates:** six three-parameter distributions: GEV, generalised logistic (log-logistic), generalised Pareto, log-normal, Pearson III, Weibull.
- **Parameter estimation:** L-moments (`lmom` package), which are more robust than maximum likelihood for short series.
- **Selection criterion, sources disagree:**
  - The 2025 paper and the code (`selec_distrib_AIC`) choose the **lowest AIC**. The log-likelihood is computed from empirical vs. theoretical CDF intervals, with k = 3 for all candidates. Shapiro-Wilk is used only to evaluate the result.
  - The GitHub README, the code header, the EIDC record and the EGU blog say selection is by **Shapiro-Wilk**.
  - To do: confirm in the GMID Methods section. Both criteria aim at the most normal-looking standardised series.
- **Results in the 2025 paper:** Weibull was selected in more than 50% of SPI/SPEI cases globally, with no clear regional pattern.

## From fitted distribution to SPEI value
1. Fit the selected distribution to the pixel's April 6-month sums.
2. Read off the cumulative probability F of this year's value, e.g. F = 0.067.
3. Convert to a standard normal score: SPEI = Φ⁻¹(F). Φ⁻¹(0.067) ≈ −1.50.

With another distribution, the same value could get F = 0.05 (SPEI −1.64) or F = 0.09 (−1.34). At our −1.5 threshold, the choice of distribution decides whether the month counts as a drought month.

## Practical implications for the drought indicator
- **Use one version consistently, and state which.** The reference log-logistic SPEI underestimates the frequency of extremes. Best-fit gets closer to the theoretical frequencies but slightly overestimates SPEI extremes at long return periods.
- **Values outside a distribution's range:**
  - Some distributions have a lower bound (e.g. Weibull). A value below it gets z = −2.88, about a 1-in-500-year drought; a value above the upper bound gets +2.88.
  - This affects < 0.26% of SPEI values according to the 2025 paper.
  - Count the −2.88 values per pixel as a QA layer.
- **Failed fits:** if no parameters can be fitted, that calendar month is NA for the pixel. This is rare.
- **No layer showing the selected distribution was found.** The code stores the AIC per candidate, but GMID does not seem to publish it. Check the supporting-information ZIP.
- **Hyper-arid pixels (SW Afghanistan):**
  - In rainless months P − AED ≈ −AED, which barely varies between years.
  - With about 45 near-identical values, the fits become unstable, the selected distribution can flip between neighbouring pixels or months, and −2.88 values become more likely.
  - Mask or flag these pixels, check the valid-month counts, and compare with the reference version.
- **Myanmar comparison:** GDO SPEI-6 uses a single distribution, so GMID best-fit vs. GDO differences partly come from the method, not only from the input data.

## Open points
- Selection criterion in GMID: AIC or Shapiro-Wilk?
- Calibration period used by GMID.
- GMID's own guidance on choosing reference vs. best-fit.
- Whether a selected-distribution layer exists.
