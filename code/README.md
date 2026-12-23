# lysimeter-analysis

Estimate actual evapotranspiration (ETa) from weighing lysimeter readings. The analysis flags non-standard events and exports time series and a run report. With daily weather, it also calculates alfalfa reference ET (ETr) and crop coefficients (ETa/ETr). An optional four-stage fit summarizes seasonal changes in the coefficient.

## Command line

```shell
python -m pip install lysimeter-analysis
run_analysis --help
```

## Local Streamlit app

Use Python 3.10 or later for the app.

```shell
python -m pip install "lysimeter-analysis[app]"
lysimeter-app
```

Supply readings from one instrument at a time. No field data are distributed with the package. See the [run guide](https://github.com/ansleybrown1337/lysimeter-analysis/blob/main/documentation/How%20to%20run.md) for file formats, calibration, event thresholds and interpretation.

## Citation and license

Brown, A. J., & Andales, A. (2026). *lysimeter-analysis* (Version 2.0.0) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25547117](https://doi.org/10.5281/zenodo.25547117)

See [CITATION.cff](https://github.com/ansleybrown1337/lysimeter-analysis/blob/main/CITATION.cff) for citation metadata. The software is licensed under the GNU General Public License, version 2 only (GPL-2.0-only).
