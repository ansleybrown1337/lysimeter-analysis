# Changelog

## 2.0.0 (2026-12-22)

### Overview

lysimeter-analysis estimates actual evapotranspiration (ETa) from weighing lysimeter observations without requiring field records or precipitation measurements. With supplemental weather data and crop dates, researchers can also estimate crop coefficients and automatically fit seasonal crop coefficient curves.

### What's new

- **Instrument-specific event thresholds** — Specify water gain in millimeters per input interval. The software converts the threshold using the active calibration and lysimeter surface area.
- **Seasonal crop coefficient fitting** — Fit an exploratory four-stage FAO-56-style curve to daily ETa divided by alfalfa reference evapotranspiration (ETr).
- **Flexible analysis periods** — Select start and end dates to process individual growing seasons.
- **Redesigned Streamlit interface** — Review input files, calibration settings and interactive visualizations, then download results and a run report.
- **Python distribution** — Run analyses from the command line with `run_analysis` or install the optional `app` extra and launch `lysimeter-app`.

### Important changes for existing users

The default water gain threshold is now 0.254 mm (0.01 inch) per input interval. Use `--threshold_mm` for millimeters. The legacy `--threshold` option still expects mV/V. Supply only one.

The large lysimeter preset now uses the November 2021 calibration of 76.20 mm per mV/V. It does not switch by date. For observations collected under the previous calibration, use `--custom_alpha 684.694 --custom_beta 9.181`.

### Known limitations

Events extending beyond the beginning or end of an analysis period may lack sufficient observations for interpolation. Review affected days before interpreting daily or cumulative ET estimates. Improved treatment of these boundary conditions remains an area for future research.

### Citation and license

Cite **Ansley J. Brown and Allan Andales** (2026), *lysimeter-analysis*, [version 2.0.0 on Zenodo](https://doi.org/10.5281/zenodo.25547117). The software is licensed under the GNU General Public License, version 2 only (`GPL-2.0-only`).

## Historical beta

The GitHub tag [V1.0](https://github.com/ansleybrown1337/lysimeter-analysis/releases/tag/V1.0) identified the beta. The package at that tag reported version 0.9.8. Version 2.0.0 begins a common version sequence for the package, citation and release tag.
