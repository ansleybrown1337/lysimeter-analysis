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

Ansley J. Brown and Allan Andales, Colorado State University. Cite the installed version using [CITATION.cff](https://github.com/ansleybrown1337/lysimeter-analysis/blob/main/CITATION.cff). The software is licensed under the GNU General Public License, version 2 only (GPL-2.0-only).
