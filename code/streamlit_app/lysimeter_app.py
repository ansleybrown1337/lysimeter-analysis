"""Streamlit interface for weighing lysimeter analysis."""

from datetime import date
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import pandas as pd
import streamlit as st

CODE = Path(__file__).resolve().parents[1]
if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))

from lysimeter_analysis import __version__  # noqa: E402
from lysimeter_analysis.dat_file_merger import (  # noqa: E402
    TIMESCALES,
    date_bounds,
    in_window,
    inspect_timestamps,
    matches_timescale,
)
from lysimeter_analysis.non_standard_events import DEFAULT_THRESHOLD_MM  # noqa: E402
from lysimeter_analysis.run_analysis import run_analysis  # noqa: E402

EXAMPLES = CODE.parent / "public_data"
HAS_EXAMPLES = (CODE / "pyproject.toml").is_file() and EXAMPLES.is_dir()
PLANTING = date(2022, 5, 15)
HARVEST = date(2022, 10, 15)
FREQUENCIES = {
    "raw": "Original readings",
    "5min": "5 minutes",
    "15min": "15 minutes",
    "h": "Hourly",
    "D": "Daily",
    "W": "Weekly",
}
PLOTS = [
    ("Non-standard events", "nse"),
    ("Actual ET", "eta"),
    ("Cumulative ET", "cumulative_eta"),
    ("Actual and reference ET", "eta_vs_etr"),
    ("Crop coefficients", "kc"),
]


def change_source():
    st.session_state.example = not st.session_state.get("example", False)
    st.session_state.pop("results", None)


def choose_files(example):
    if HAS_EXAMPLES:
        st.button(
            "Use my uploads" if example else "Use example data",
            on_click=change_source,
            type="secondary" if example else "primary",
        )
    with st.expander("Upload files for one lysimeter", expanded=not example):
        data = st.file_uploader(
            "Lysimeter readings (.dat)",
            type="dat",
            accept_multiple_files=True,
            help="Include Min5, Min15, Min60 or Daily in each filename.",
        )
    with st.expander("Optional weather, events and coefficients"):
        weather = st.file_uploader("Daily weather (optional)", type=["dat", "csv"])
        manual = st.file_uploader("Manual non-standard events (optional)", type="csv")
        calibration = st.file_uploader("Sensor coefficients (optional)", type="csv")
        if example:
            st.info("Select Use my uploads to analyze these files.")
    if example:
        data = [EXAMPLES / "test_lysimeter_data_Min15.dat"]
        weather = EXAMPLES / "example_weather_data.dat"
        manual = EXAMPLES / "manual_nse_events.csv"
        calibration = EXAMPLES / "coefficients.csv"
        sources = [*data, weather, manual, calibration]
        for source in sources:
            if not source.is_file():
                st.error(f"Missing example file in public_data — {source.name}")
                st.stop()
        st.write("**2022 large lysimeter example** · Review the dates and settings below.")
        st.caption(" · ".join(f.name for f in sources))
        st.caption(
            "Demonstration only. Do not use the example results to estimate site water use "
            "or derive crop coefficients for irrigation scheduling."
        )
    return data, weather, manual, calibration


def identity(source):
    if isinstance(source, Path):
        return (source.name, source.stat().st_mtime_ns)
    if source is not None:
        return (source.name, source.file_id)
    return None


def preview(source, weather=False):
    # Cache only timestamps and only within this session.
    cache = st.session_state.setdefault("timestamps", {})
    key = (identity(source), weather)
    if key not in cache:
        try:
            if isinstance(source, Path):
                with source.open("rb") as stream:
                    times = inspect_timestamps(stream, weather)
            else:
                times = inspect_timestamps(source, weather)
        except (ValueError, OSError) as error:
            st.error(f"{source.name} — {error}")
            st.stop()
        cache[key] = times
    return cache[key]


def select_window(files, example):
    coverage = []
    series = []
    for source in files:
        times = preview(source)
        coverage.append(
            {
                "File": source.name,
                "First reading": str(times.min()),
                "Last reading": str(times.max()),
                "Readings": int(times.count()),
                "Invalid timestamps": int(times.isna().sum()),
            }
        )
        series.append(times.dropna())
    times = pd.concat(series, ignore_index=True)
    first, last = times.min().date(), times.max().date()
    st.subheader("Analysis dates")
    st.write(f"**{first} through {last}** · {len(times):,} readings")
    st.dataframe(pd.DataFrame(coverage), hide_index=True)
    if any(row["Invalid timestamps"] for row in coverage):
        st.warning("Rows with invalid timestamps will be excluded.")
    st.caption(
        "Both dates are included. To exclude winter, run each growing season separately."
    )
    key = tuple(map(identity, files))
    left, right = st.columns(2)
    start = left.date_input(
        "Start date",
        PLANTING if example else first,
        min_value=first,
        max_value=last,
        key=f"start-{key}",
    )
    end = right.date_input(
        "End date",
        HARVEST if example else last,
        min_value=first,
        max_value=last,
        key=f"end-{key}",
    )

    def reset_dates():
        st.session_state[f"start-{key}"] = first
        st.session_state[f"end-{key}"] = last

    st.button(
        "Use full date range", on_click=reset_dates, disabled=start == first and end == last
    )
    if start is None or end is None:
        st.info("Choose both analysis dates.")
        st.stop()
    if start > end:
        st.error("Start date must be on or before the end date.")
        st.stop()
    selected = times[in_window(times, *date_bounds(start, end))]
    if len(selected) < 2:
        st.error("Choose dates containing at least two lysimeter readings.")
        st.stop()
    if selected.duplicated().any():
        st.error("Duplicate timestamps. Check for overlapping files and use one lysimeter.")
        st.stop()
    st.caption(
        f"Selected {len(selected):,} of {len(times):,} readings · "
        f"{selected.min()} through {selected.max()}"
    )
    missing = (end - start).days + 1 - selected.dt.normalize().nunique()
    if missing:
        st.warning(
            f"{missing:,} calendar day(s) have no readings. An empty interval can "
            "appear as zero ET in aggregated results. Check these gaps before use."
        )
    return start, end


def stage(source, folder, name=None):
    if source is None or isinstance(source, Path):
        return source
    path = folder / (name or source.name)
    path.write_bytes(source.getbuffer())
    return path


def analyze(files, weather, manual, calibration, settings):
    with TemporaryDirectory(prefix="lysimeter-") as temp:
        folder = Path(temp)
        data_dir = folder / "readings"
        data_dir.mkdir()
        for source in files:
            if isinstance(source, Path):
                # Include only the selected example, even if public_data grows.
                shutil.copyfile(source, data_dir / source.name)
            else:
                stage(source, data_dir)
        return run_analysis(
            data_directory=data_dir,
            output_directory=None,
            weather_file_path=stage(weather, folder, "weather.dat"),
            manual_nse_file_path=stage(manual, folder, "events.csv"),
            calibration_file=stage(calibration, folder, "coefficients.csv"),
            **settings,
        )


def show_results(results, start, end):
    frame, *figures, report = results
    stem = f"{start}_{end}"
    st.subheader("Results")
    unit = "row" if len(frame) == 1 else "rows"
    st.success(f"{len(frame):,} output {unit} for {start} through {end}")
    if "ETr" in frame:
        missing = frame["ETr"].isna().sum()
        if missing:
            st.warning(
                f"Reference ET is missing for {missing} of {len(frame)} days. "
                "Check the daily weather file before using crop coefficients."
            )
        if figures[-1] is None and missing < len(frame):
            st.info(
                "The crop dates fall outside the analysis period. No Kc plot is available."
            )
    left, right = st.columns(2)
    left.download_button(
        "Download results (CSV)",
        frame.to_csv(index=False),
        f"lysimeter_{stem}.csv",
        "text/csv",
    )
    right.download_button("Download report", report, f"report_{stem}.txt", "text/plain")
    with st.expander("Run details"):
        st.text(report)
    # Render and serialize just the plot the user is viewing.
    plots = {
        title: (name, fig) for (title, name), fig in zip(PLOTS, figures) if fig is not None
    }
    title = st.selectbox("Plot", list(plots), index=len(plots)-1 if figures[-1] is not None else 0)
    name, fig = plots[title]
    if figures[-1] is not None and figures[-1].layout.meta["fits"]:
        rows = figures[-1].layout.meta["fits"]
        st.subheader("Estimated crop stages")
        st.caption("Least squares by load cell. Diamonds mark estimated transitions on the "
                   "crop coefficient plot. Verify dates against field observations.")
        for row in rows:
            if "Warning" in row:
                st.warning(f"{row['Series']} — {row['Warning']}")
        table = pd.DataFrame(rows)
        st.dataframe(table.drop(columns=["Warning"], errors="ignore").round(4).set_index("Series").T.fillna("—").astype(str))
        st.download_button("Download Kc parameters (CSV)", table.to_csv(index=False),
                           f"kc_parameters_{stem}.csv", "text/csv")
    st.plotly_chart(fig, width="stretch")
    st.download_button(
        f"Download {title} plot (HTML)", fig.to_html(), f"{name}_{stem}.html", "text/html"
    )


def main():
    st.set_page_config(page_title="Lysimeter analysis", layout="centered")
    st.title("Lysimeter analysis")
    st.write(
        "Estimate actual evapotranspiration (ETa) from load cell readings. "
        "Add daily weather to calculate reference ET (ETr) and crop coefficients (Kc)."
    )
    st.caption(
        f"v{__version__} · [Ansley J. Brown](mailto:Ansley.Brown@colostate.edu) and Allan Andales · "
        "[File formats](https://github.com/ansleybrown1337/lysimeter-analysis/tree/main/documentation) · "
        "[Tutorial](https://www.loom.com/share/9c793730e6914da0ae5b7aee1609f762) · "
        "[Source](https://github.com/ansleybrown1337/lysimeter-analysis)"
    )
    example = HAS_EXAMPLES and st.session_state.get("example", False)
    files, weather, manual, calibration = choose_files(example)
    active = {identity(f) for f in [*files, weather]}
    cache = st.session_state.setdefault("timestamps", {})
    for key in list(cache):
        if key[0] not in active:
            del cache[key]
    if not files:
        st.session_state.pop("results", None)
        return

    scales = [s for s in TIMESCALES if any(matches_timescale(f.name, s) for f in files)]
    if not scales:
        st.error("Include Min5, Min15, Min60 or Daily in the lysimeter filenames.")
        return
    scale = st.selectbox("Input timescale", scales, disabled=len(scales) == 1)
    ignored = [f.name for f in files if not matches_timescale(f.name, scale)]
    if ignored:
        st.warning("Files excluded by this timescale — " + ", ".join(ignored))
    files = [f for f in files if matches_timescale(f.name, scale)]
    names = [f.name.lower() for f in files]
    if len(names) != len(set(names)) or any(
        "/" in name or "\\" in name or ":" in name for name in names
    ):
        st.error("Use unique filenames without directory paths.")
        return
    start, end = select_window(files, example)

    st.subheader("Analysis settings")
    left, right = st.columns(2)
    periods = {"Min5": "5min", "Min15": "15min", "Min60": "h", "Daily": "D"}
    intervals = list(FREQUENCIES)
    options = ["raw"] + intervals[intervals.index(periods[scale]) :]
    frequency = left.selectbox(
        "Output interval",
        options,
        index=options.index("D"),
        format_func=FREQUENCIES.get,
        key=f"frequency-{example}-{scale}",
    )
    if frequency == "raw":
        frequency = None
    lysimeter = right.selectbox(
        "Load cell calibration",
        ["LL", "SL", "Custom"],
        format_func={"LL": "Large (LL)", "SL": "Small (SL)", "Custom": "Custom"}.get,
        key=f"cell-{example}",
    )
    alpha = beta = None
    if lysimeter == "Custom":
        left, right = st.columns(2)
        alpha = left.number_input("Alpha (kg per mV/V)", 1.0, 10000.0, value=None)
        beta = right.number_input("Surface area (m²)", 0.01, 1000.0, value=None)
        st.latex(
            r"\text{Calibration factor} = \alpha / \beta \quad [\mathrm{mm}/(\mathrm{mV/V})]"
        )
    threshold_mm = st.number_input(
        "Water gain threshold for event detection (mm)",
        min_value=0.0,
        value=DEFAULT_THRESHOLD_MM,
        step=0.001,
        format="%.3f",
        key=f"threshold-mm-{example}",
        help=(
            "Start with the depth your rain gauge records per tip. For example, "
            "0.01 inch per tip equals 0.254 mm. The selected calibration converts "
            "this depth to a load cell signal. Rain, irrigation and other weight "
            "gains can all trigger a flag."
        ),
    )
    st.caption("Flag a possible event when the water gain between consecutive readings "
               "exceeds this depth.")
    settings = dict(
        input_timescale=scale,
        frequency=frequency,
        lysimeter_type=lysimeter,
        custom_alpha=alpha,
        custom_beta=beta,
        threshold_mm=threshold_mm,
        start_date=start,
        end_date=end,
    )
    if weather is not None and frequency != "D":
        st.info("Select daily output to include weather, ETr and Kc.")
        weather = None
    if weather is not None:
        methods = {"fao56": "FAO-56 style · Four stages", "polynomial": "Quadratic",
                   "none": "Observed values only"}
        settings["kc_fit"] = st.selectbox("Kc curve", list(methods), format_func=methods.get)
        if settings["kc_fit"] == "fao56":
            st.caption("Enter planting and harvest dates below for one complete crop cycle. "
                       "The fit estimates stage transitions from ETa / alfalfa ETr.")
        daily = preview(weather, weather=True) - pd.Timedelta(days=1)
        st.caption(
            f"Weather covers {daily.min().date()} through {daily.max().date()} "
            "after assigning midnight readings to the previous day."
        )
        if daily.isna().any():
            st.warning(f"Excluded {daily.isna().sum()} unreadable weather timestamp(s).")
        if not in_window(daily, *date_bounds(start, end)).any():
            st.warning(
                "Weather falls outside the selected dates. Only ETa will be available."
            )
        with st.expander("Weather station and crop dates", expanded=not example):
            left, right = st.columns(2)
            settings["latitude"] = left.number_input(
                "Latitude (degrees)",
                -90.0,
                90.0,
                38.0385,
                0.0001,
                format="%.4f",
                key=f"lat-{example}",
            )
            settings["elevation"] = right.number_input(
                "Elevation (m)",
                value=1274.064,
                step=1.0,
                format="%.3f",
                key=f"elev-{example}",
            )
            planting = left.date_input(
                "Planting date", PLANTING if example else None, key=f"plant-{example}"
            )
            harvest = right.date_input(
                "Harvest date", HARVEST if example else None, key=f"harvest-{example}"
            )
            st.caption(
                "Crop dates set the Kc plot and fit window. They do not change measured ET."
            )
            if (planting is None) != (harvest is None) or (planting and planting > harvest):
                st.error("Enter both crop dates in chronological order, or clear both.")
                st.stop()
            settings.update(planting_date=planting, harvest_date=harvest)

    if lysimeter == "Custom" and (alpha is None or beta is None):
        st.info("Enter both custom calibration values to continue.")
        return
    signature = (tuple(map(identity, [*files, weather, manual, calibration])), settings)
    if st.session_state.get("run_inputs") != signature:
        st.session_state.pop("results", None)
    if st.button("Run analysis", type="primary"):
        st.session_state.pop("results", None)
        try:
            with st.spinner("Calculating evapotranspiration…"):
                results = analyze(files, weather, manual, calibration, settings)
            st.session_state.results = results
            st.session_state.run_inputs = signature
        except (ValueError, OSError, KeyError, TypeError) as error:
            st.error(
                f"Could not complete the analysis. Check the input files and settings. {error}"
            )
    if "results" in st.session_state:
        show_results(st.session_state.results, start, end)


if __name__ == "__main__":
    main()
