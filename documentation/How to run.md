# Run a lysimeter analysis

## Use Streamlit

Open the [hosted app](https://csu-lysimeter-analysis.streamlit.app/) or follow the local instructions below to run this checkout. Features on the hosted site depend on the deployed branch.

1. Choose **Use example data** if available or upload one or more [lysimeter files](./Lysimeter%20Input%20Data%20Formatting.md) from **one instrument**. Each filename needs a timescale such as `Min5`, `Min15`, `Min60` or `Daily`. For a mixed set, select one timescale and review the excluded files.
2. Optionally add [daily weather](./Weather%20Input%20Data%20Formatting.md), [manual events](./Manual%20NSE%20Event%20File%20Formatting.md) and [sensor coefficients](./Sensor%20Coefficients%20Formatting.md). **Use my uploads** switches back from the example.
3. Check the first and last timestamps for each file. Set **Start date** and **End date**. Uploads default to all available readings. Both dates are inclusive in logger time. **Use full date range** resets the selection.
4. Check the retained count, output interval, load cell calibration and event threshold. Choose **Daily** for ETr and Kc. Verify station latitude and elevation for your site. Enter planting and harvest dates for a four-stage fit. Other plot options can use the full analysis period.
5. Choose **Run analysis**. Download the CSV and report, then select each plot you want to save as interactive HTML. Changing inputs or settings requires a new run.

### Fit a seasonal crop coefficient curve

Choose **Daily**, load weather data and select **FAO-56 style · Four stages** in Streamlit. In Python use `kc_fit="fao56"` or add `--kc_fit fao56` to the example command below. Python and the command line retain the quadratic default (`polynomial`). Use `none` for observations alone.

The curve follows the [FAO-56 stage geometry, Chapter 6](https://www.fao.org/4/x0490e/x0490e0b.htm). Each load cell supplies daily ETa divided by **alfalfa reference ETr**. Use the fitted values as empirical alfalfa-based ratios. FAO grass-reference tables use a different denominator. Fit one crop cycle at a time and check estimated transition dates against field observations.

The [fitter](../code/lysimeter_analysis/kc_curve.py) uses a seeded differential evolution search over three integer dates. For each candidate, ordinary least squares estimates the initial, mid-season and final levels. The initial and mid-season stages are flat. Development rises linearly and late season declines linearly. Only nonnegative levels with a higher mid-season plateau qualify. Each usable day has equal weight. Missing days retain their calendar positions. Inspect extreme ratios and partial days before interpreting the result.

The initial safeguards are software choices. A cycle must span 28–366 elapsed days, with at least 20 usable days, observations in both endpoint weeks and at least four observations per stage. Each stage must span at least seven days. The app flags fits reaching that minimum and skips unsupported fits. Estimates are exploratory and have no confidence intervals.

The report and parameter download include stage dates, coefficient levels, sample size and in-sample RMSE in coefficient units. The results CSV retains observed Kc and adds `*_Kc_fao56` predictions within the fitted window, including gaps. Days without logger readings (`Kc_day_has_readings=False`), nonfinite ratios and nonpositive or nonfinite ETr do not contribute to fitting.

### Selecting a season

Each run covers one continuous interval. For May through October in two different years, run each year separately. A single selection from May of one year to October of the next includes the intervening winter. No snow correction is applied.

The reader scans timestamps and filters records before sensor calibration, event detection, differencing and interpolation. Changes in load use only the retained readings. The first observation has no preceding reading in that run. Cumulative ET starts over with each run. Reprocessing a subset can therefore differ from cropping an existing plot.

Invalid timestamps are excluded. The app rejects duplicate timestamps within the selection. Check for gaps and partial days before interpreting totals. An empty resampling interval can appear as zero ET. Weekly timestamps label the week ending Sunday, which can fall after the last observation.

**Check events at the start and end of the selection.** The ET filter needs an unflagged observation on each side of a flagged interval for linear interpolation. If either endpoint is missing, flagged estimates can persist, including negative ETa. This can affect daily and cumulative totals even on a day with a complete set of timestamps. If adjacent observations are available, repeat the analysis with a wider date range and compare the affected days. Otherwise, flag those days for review. The algorithm does not assign a fixed nighttime ET rate.

### What the example loads

The [four public files](../public_data) include 15-minute lysimeter readings, weather, manual events and sensor coefficients. The lysimeter record spans March 4, 2022, through January 10, 2023. The example uses May 15 through October 15, 2022, for both the analysis and crop dates. It selects 14,784 readings and produces 154 daily rows.

The example uses the [November 2021 large lysimeter calibration](./Load%20Cell%20Calibration.pdf) with alpha 699.5922 kg per mV/V, surface area 9.181 m² and a conversion factor of 76.20 mm per mV/V. The default event threshold of 0.254 mm corresponds to about 0.003333 mV/V. The station settings are 38.0385° latitude and 1,274.064 m elevation. Use this example only to check the workflow. Supply site-specific inputs for research.

For records collected under the previous LL calibration, including the 2021 growing season, use `--custom_alpha 684.694 --custom_beta 9.181`. The preset does not switch by date.

## Run locally

For restricted observations, run the application on an approved local computer. Use Python 3.10 or later for Streamlit.

### Install from PyPI after publication

```shell
python -m pip install "lysimeter-analysis[app]"
lysimeter-app
```

The installed app accepts uploaded files. The example button requires a repository checkout with the example files. For the command line alone, install with `python -m pip install lysimeter-analysis` and run `run_analysis --help`.

### Install from a checkout

Run these commands from the repository root in an activated Python environment.

```shell
python -m pip install -e "./code[app]"
lysimeter-app
```

For the package and command-line tool alone, install with `python -m pip install -e ./code`. The package requires Python 3.9 or later. Run `run_analysis --help` for all options.

### Reproduce the example from the command line

Run this command from the repository root. It creates the output folder if needed.

```shell
run_analysis --data_directory public_data --output_directory private_test_output --input_timescale Min15 --frequency D --lysimeter_type LL --threshold_mm 0.254 --start_date 2022-05-15 --end_date 2022-10-15 --calibration_file public_data/coefficients.csv --manual_nse_file_path public_data/manual_nse_events.csv --weather_file_path public_data/example_weather_data.dat --planting_date 05-15-2022 --harvest_date 10-15-2022 --latitude 38.0385 --elevation 1274.064
```

The original `python code/scripts/run_analysis.py` command accepts the same arguments.

| Option | Meaning |
| --- | --- |
| `--data_directory`, `--output_directory`, `--input_timescale` | Required input folder, export folder and filename keyword. |
| `--start_date`, `--end_date` | Optional inclusive dates in YYYY-MM-DD format. Either bound may be omitted. |
| `--frequency` | Omit to keep original readings. Use `5min`, `15min`, `h`, `D` or `W` for an equal or longer interval. |
| `--lysimeter_type` | `LL` (default) or `SL`. Verify the event threshold for the selected instrument. |
| `--custom_alpha`, `--custom_beta` | Supply both to override preset load cell calibration. The separate coefficients CSV applies to auxiliary sensors. |
| `--threshold_mm` | Water gain in mm per input interval. Gains above this value trigger an automatic flag. Defaults to 0.254 mm (0.01 inch). |
| `--threshold` | Legacy mV/V alternative. Use one threshold option at a time. To reproduce the former LL default, pass `--threshold 0.0034`. |
| `--planting_date`, `--harvest_date` | Optional pair in MM-DD-YYYY format for the Kc plot. |

### Call the package in Python

```python
from lysimeter_analysis.run_analysis import run_analysis

data, *plots, report = run_analysis(
    data_directory="public_data", output_directory=None,
    calibration_file=None, input_timescale="Min15", lysimeter_type="LL",
    threshold_mm=0.254, frequency="D", start_date="2022-06-01", end_date="2022-06-30",
)
print(report)
```

Passing `output_directory=None` returns results in memory. A directory path also writes the CSV, report and applicable HTML plots. The report counts flagged readings per load cell. A single event can span multiple readings. Aggregated cumulative ET columns contain the last running total in each interval. Exports from version 0.9.8 summed those running totals and should be regenerated before use.

To run the regression suite after installing the app dependencies, use `python -m unittest discover -s code/tests -v`.
