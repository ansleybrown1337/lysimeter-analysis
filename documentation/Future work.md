# Future work

[Scientific research](#scientific-research) · [Software and Streamlit](#software-and-streamlit) · [Tracking progress](#tracking-progress)

**First paper.** The [2022 comparison](../README.md#algorithm-validation) supports a focused question. How closely did the Python workflow reproduce the manual Excel estimates of daily actual evapotranspiration (ETa) for one crop on the large lysimeter at the Arkansas Valley Research Center? Both workflows use the same weighing record. Agreement alone cannot establish absolute accuracy or performance across crops, instruments or winters.

**Recommended order.** Reproduce the comparison and document the calibration first. Reserve a second season for independent evaluation before tuning the cleaning rules. A study of winter ETa or a validated uncertainty model could follow separately. The [public example](../README.md#data-disclosure) is for demonstrating the software. Keep it separate from the observations used for scientific evaluation.

## Scientific research

### S1. Reproduce the 2022 comparison before submission

- [ ] Recover the original logger files, workbook formulas, event log, analysis settings and code revision. Identify the crop, dates, excluded days, sampling interval, midnight convention and treatment of the two load cells. Record which manual event labels, if any, the Python analysis used.
- [ ] **Verify the original Python validation settings.** The [LL preset](../code/lysimeter_analysis/load_cell_calibration.py) now matches the [November 2021 calibration table](./Load%20Cell%20Calibration.pdf) and the 2022 manual budget at 76.20 mm per mV/V. The [archived example report](../public_output/run_report_20240906_142814.txt) used the earlier 74.5773 mm per mV/V. Confirm the factor used in the historical Python comparison before attributing differences to calibration. Preserve the original comparison and report the rerun separately.
- [ ] Regenerate [Figure 3](../figs/1to1-LL2022.png) and [Figure 4](../figs/et-timeseries.png) from one table of paired daily values. Reconcile daily totals, running totals and the ETa/ETc labels with the source columns. Recalculate the reported RMSE of 0.324 mm and index of agreement of 0.999. Document the exact index formula, paired sample size and any discrepancies. These statistics remain historical until reproduced.
- [ ] Report mean signed difference (Python minus Excel), mean absolute difference and season-total difference over the same paired days. Plot differences against mean daily ETa and inspect the largest discrepancies against field logs. Distinguish fully automatic runs from runs supplied with manual event labels.
- [ ] Define acceptable daily and seasonal differences for the intended use before claiming interchangeability. If reporting labor savings, measure analyst time, manual corrections and computation time separately on the same record.

### S2. Test a second year, then additional crops and instruments

- [ ] Freeze the processing rules before examining a second year. Prefer the same crop and instrument first if available. If both crop and year change, report the combined contrast and avoid attributing the difference to crop alone.
- [ ] Extend to other crops, irrigation regimes and both large and small lysimeters. Document calibration history, effective area, sampling frequency, maintenance and event records. Hold out complete instrument–season combinations for testing.
- [ ] Repeat S1 by season and instrument. Separate dry days, rainfall, irrigation, drainage and maintenance. Report missed and falsely detected events using a predefined timing tolerance. Count events separately from flagged readings.
- [ ] Have a second analyst independently review a subset of difficult periods. Quantify disagreement between reviewers alongside differences between Python and Excel.

### S3. Quantify uncertainty in daily and seasonal ETa

Start by distinguishing uncertainty in **average agreement** from uncertainty in **an individual ETa estimate**. Each requires its own evidence and output.

- [ ] **Average agreement.** Estimate a standard error and confidence interval for the mean paired daily difference. Evaluate a [block bootstrap](https://otexts.com/fpp2/bootstrap.html) that resamples consecutive days together. Check sensitivity to block length and seasonal trends. Limit inference from one season to that setting.
- [ ] **Cleaning and interpolation.** Mask observed stretches of otherwise usable data, matching typical event durations and times of day. Compare reconstructed and withheld totals by gap length. Assess real events separately because masking cannot recreate the water added or removed during an event.
- [ ] **Measurement uncertainty.** Estimate contributions from calibration, sensor noise and drift, event timing and interpolation. Use [Monte Carlo propagation](https://www.bipm.org/en/doi/10.59161/jcgm101-2008) where input distributions are defensible. Preserve shared calibration errors and temporal dependence across a simulated season. Sum each simulated series before deriving seasonal bounds. Report unsupported parameter ranges as sensitivity scenarios.
- [ ] **Alternative models.** Compare a Bayesian hierarchical model across instruments and seasons with a simpler baseline. Test machine-learning quantile regression for prediction intervals if enough independent records exist. Specify whether each interval targets latent ETa, a future manual estimate or a mean difference.
- [ ] **Release criterion.** Predefine the interval level, acceptable coverage and useful width. Evaluate coverage and width on held-out records by event type and interpolation fraction. Agreement with Excel evaluates predictions of Excel results. Establish a separate reference and its uncertainty before claiming coverage of true ETa.

### S4. Decide when to exclude winter observations

- [ ] Until winter performance is established, use [separate analysis windows](./How%20to%20run.md#selecting-a-season) for growing seasons. Document excluded dates and reasons. Label the resulting totals as seasonal and leave excluded periods missing.
- [ ] Identify snow accumulation, redistribution, melt and freeze–thaw periods from field logs, photographs and weather observations. Include snow-free winter days and mark uncertain event times.
- [ ] Compare exclusion, the current method and proposed corrections against independently reviewed water balances. Report error, event detection and the proportion of days retained for each condition. Test proposed rules on a held-out winter. Retain exclusion where the evidence cannot support an estimate.

### S5. Test sensitivity to filtering and record boundaries

- [ ] **Events at the beginning or end of a record.** The ET filter cannot interpolate across a flagged interval without valid observations on both sides. Test a warning that identifies affected dates and durations. Truncate otherwise complete records at known events and compare estimates against the full record. Evaluate nighttime, daytime and overnight events extending past sunrise separately. Assess bias in daily and seasonal ETa across crops before adopting any replacement rate.

- [ ] Compare continuous and separate runs across partial days, gaps, midnight events and changes in sampling interval. Test the [event threshold](../code/lysimeter_analysis/non_standard_events.py) and [cleaning rules](../code/lysimeter_analysis/water_balance.py) for negative values, 70% changes and three-standard-deviation departures. Quantify effects on daily peaks and seasonal totals. Define when to flag or withhold incomplete estimates.
- [ ] Benchmark an independently verified implementation of the adaptive window and adaptive threshold filter, including [alternative interpolation schemes](https://hess.copernicus.org/articles/20/2309/2016/hess-20-2309-2016.html). Audit the experimental [utility](../code/lysimeter_analysis/utils.py) before using it as a comparator.

### S6. Verify weather inputs before interpreting ETr and Kc

- [ ] Check station units, sensor identities, averaging periods, radiation totals and the [reader’s previous-day convention](../code/lysimeter_analysis/weather.py) against the logger program. The [example record](../public_data/example_weather_data.dat) stamped May 16, 2022, lists 8.83 m/s at 2 m and 200.5 km/day of wind run. A full day at that mean speed implies 762.9 km. Establish whether anonymization, sampling or scaling explains the difference. Preserve the original file.
- [ ] Independently check reference ET (ETr) on selected days before interpreting crop coefficients (Kc). Verify the weather source for Figure 4 separately from the public example.

## Software and Streamlit

The [run guide](./How%20to%20run.md) covers existing features. The following tasks are proposed improvements.

### Before a paper or public software release

- [ ] **Make missing data visible.** Show expected and observed readings, longest gap and partial days. Test that an empty day stays missing in the [aggregation](../code/lysimeter_analysis/utils.py), CSV and plots, while a measured zero remains zero. Flag any cumulative total spanning a gap.
- [ ] **Guide the user through setup.** Provide downloadable input templates, plain-language column names and units, and a preview of the selected files, instrument, calibration, event threshold and station settings. For an invalid file, identify the column or row and show an example correction.
- [ ] **Show how each estimate was obtained.** Let users select a day and inspect measured load changes, manual and automatic events, interpolated readings and final ETa. Verify the meaning of `_ETa_Raw` because [event interpolation](../code/lysimeter_analysis/water_balance.py) can already modify it. Preserve original readings and record every user override.
- [ ] **Test with non-coders.** Ask a first-time user to run the example, correct a malformed upload, exclude winter, identify an incomplete day and download the correct ETa column without coaching. Record errors, time and requests for help. Retest after revisions.
- [ ] **Make a run reproducible.** Offer one download with tables, a column dictionary, figures, warnings, settings, input checksums and software versions. Reload the settings and verify that Streamlit and the command line reproduce the same numeric results.
- [ ] **Prepare the publication archive.** Review data permissions and repository history, especially raw files and generated plots outside the example folders. Add citation metadata and release notes, archive the exact software version, and document access to validation data. Provide a script that regenerates the manuscript tables and figures from authorized inputs.
- [ ] **Automate release checks.** Build and install the package in a clean environment and run the [tests](../code/tests) on supported platforms. Test the end date, midnight events, missing days, cumulative totals, example settings and the distinction between flagged readings and events.

### Next improvements

- [ ] **Run several seasons together.** Preview recurring dates by year and allow exceptions. Give each season its own report and cumulative series. Verify that no load difference crosses an excluded winter.
- [ ] **Display uncertainty after S3.** Export ETa, units, lower and upper bounds, interval type, level, method and quality flags. Explain what the interval covers in plain language. Show “Uncertainty unavailable” where evidence is insufficient. Keep the fraction interpolated visible as a separate diagnostic.
- [ ] **Keep long records responsive.** Benchmark memory, runtime and browser response on multi-year five-minute data. Add progress feedback and test display-only thinning that preserves extrema and event markers. Confirm that full-resolution exports remain identical.

## Tracking progress

Use the checkboxes for completion. For each active task, record the owner, target date, dataset identifiers, software revision, acceptance criteria and a link to the evidence. Log exclusions, unresolved discrepancies and the decision to adopt, revise or defer a change. No assignments or deadlines have been set.
