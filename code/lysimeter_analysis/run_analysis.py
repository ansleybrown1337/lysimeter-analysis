# lysimeter_analysis/run_analysis.py
import argparse
from colorama import Fore, Style
from pathlib import Path
import lysimeter_analysis as ly
from lysimeter_analysis.non_standard_events import DEFAULT_THRESHOLD_MM


def run_analysis(
    data_directory,
    output_directory,
    calibration_file,
    input_timescale,
    manual_nse_file_path=None,
    frequency=None,
    lysimeter_type=None,
    custom_alpha=None,
    custom_beta=None,
    threshold=None,
    weather_file_path=None,
    planting_date=None,
    harvest_date=None,
    elevation=1274.064,
    latitude=38.0385,
    start_date=None,
    end_date=None,
    kc_fit="polynomial",
    *,
    threshold_mm=None,
):
    """
    Run the lysimeter analysis process, which includes data merging, calibration,
    NSE detection, ETa calculation, water balance analysis, and optional comparison
    with weather data.

    Parameters:
    -----------
    data_directory : str
        The directory containing the lysimeter data files (.dat) to process.
    output_directory : str
        Directory for exports, or None for in-memory results only.
    calibration_file : str
        The path to the calibration coefficients CSV file.
    input_timescale : str
        The timescale of the input data (e.g., Min15).
    manual_nse_file_path : str, optional
        Path to the CSV file containing manually defined NSEs (default is None).
    frequency : str, optional
        The frequency to aggregate the data (e.g., H for hourly, D for daily).
    lysimeter_type : str, optional
        The type of lysimeter (SL or LL). If not provided, defaults to using custom
        values or LL.
    custom_alpha : float, optional
        Custom alpha value for load cell calibration (kg/mV/V) (default is None).
    custom_beta : float, optional
        Custom beta value for load cell calibration (surface area in m²) (default is
        None).
    threshold : float, optional
        Legacy event threshold in mV/V. Mutually exclusive with threshold_mm.
    threshold_mm : float, optional
        Flag positive water-equivalent gains exceeding this depth per input
        interval. Defaults to 0.254 mm when neither threshold is supplied.
    weather_file_path : str, optional
        Path to the weather data file for ETr calculation (default is None).
    planting_date : str, optional
        The lysimeter crop planting date in the format 'MM-DD-YYYY'.
    harvest_date : str, optional
        The lysimeter crop harvest date in the format 'MM-DD-YYYY'.
    elevation : float, optional
        The elevation of the lysimeter site in meters (default is 1274.064).
    latitude : float, optional
        The latitude of the lysimeter site in decimal degrees (default is 38.0385).

    kc_fit : str
        Daily curve method: fao56, polynomial, or none.
    start_date, end_date : str or date, optional
        Inclusive calendar dates (YYYY-MM-DD) applied before calibration.

    Returns:
    --------
    eta_df : pd.DataFrame
        The final dataframe containing NSE columns, ETa, ETr, and Kc if applicable.
    nse_fig : plotly.graph_objects.Figure
        The Plotly figure object of NSE detection results.
    eta_fig : plotly.graph_objects.Figure
        The Plotly figure object of ETa timeseries with NSEs highlighted.
    cumulative_eta_fig : plotly.graph_objects.Figure
        The Plotly figure object of cumulative ETa over time.
    etr_vs_eta_fig : plotly.graph_objects.Figure or None
        The Plotly figure object of ETa vs ETr comparison, or None if not applicable.
    kc_with_fit_fig : plotly.graph_objects.Figure or None
        The Plotly figure object of Kc values with selected fit, or None if not
        applicable.
    report_str : str
        The run report as a single string.

    Notes:
    ------
    This function orchestrates the entire lysimeter analysis process, including data
    merging, NSE detection, ETa and water balance calculations, and optional weather data
    comparison.
    It generates and saves relevant plots and returns them for further use.
    """
    if output_directory is not None:
        Path(output_directory).mkdir(parents=True, exist_ok=True)
    if (custom_alpha is None) != (custom_beta is None):
        raise ValueError("Provide both custom alpha and beta, or leave both blank.")

    # Event detection and ET must use the same instrument calibration.
    calibration = ly.load_cell_calibration.LoadCellCalibration()
    if custom_alpha is not None:
        calibration.set_alpha(custom_alpha)
        calibration.set_beta(custom_beta)
        calibration.get_calibration_factor()
    else:
        calibration.get_calibration_factor(lysimeter_type)
    nse_detector = ly.non_standard_events.NonStandardEvents(
        calibration_factor=calibration.calibration_factor,
        threshold_mm=threshold_mm,
        threshold=threshold,
    )

    # Start report timer
    report_generator = ly.report_generator.ReportGenerator()

    # Load, merge, and calibrate data
    merger = ly.dat_file_merger.DatFileMerger()
    merger.set_data_directory(data_directory)
    merger.set_output_directory(output_directory)
    if calibration_file:
        merger.set_calibration_file(calibration_file)
    merger.set_timescale(input_timescale)
    calibrated_df = merger.clean_and_calibrated_data(start_date, end_date)
    if len(calibrated_df) < 2:
        raise ValueError("Select at least two readings to calculate changes in load.")
    report_generator.add_file_info(merger.get_merged_files())
    report_generator.add_window(
        calibrated_df["TIMESTAMP"], start_date, end_date, merger.invalid_timestamps
    )

    # Identify Non-Standard Events (NSE)
    nse_detector.set_dataframe(calibrated_df)
    nse_detector.set_possible_columns(ly.dat_file_merger.LOAD_CELLS)
    nse_detector.set_output_directory(output_directory)

    ## Load and integrate manually defined NSEs if provided
    if manual_nse_file_path:
        nse_detector.load_manual_nse(manual_nse_file_path)

    ## Detect NSEs using the automatic method
    nse_df = nse_detector.detect_nse()

    ## Plot NSEs after integrating manual NSEs
    nse_fig = nse_detector.plot_nse()

    # Calculate Water Balance
    water_balance = ly.water_balance.WaterBalance()
    water_balance.set_dataframe(nse_df)
    water_balance.set_output_directory(output_directory)
    water_balance.set_custom_calibration_factor(calibration.calibration_factor)
    eta_df = water_balance.calculate_eta()
    eta_fig = water_balance.plot_eta_with_nse()
    cumulative_eta_fig = water_balance.plot_cumulative_eta()

    # Resampling can turn empty days into zeros. Exclude them from the curve.
    if frequency == "D" and weather_file_path and kc_fit == "fao56":
        observed_days = eta_df["TIMESTAMP"].dt.normalize().unique()

    # Aggregate data if frequency is specified
    if frequency:
        eta_df = ly.utils.aggregate_data(
            eta_df, frequency, timestamp_col="TIMESTAMP", input_timescale=input_timescale
        )

    # Compare ETa to ASCE PM ETr via local weather data (daily for now)
    ## initialize figs to be None if weather data is not provided
    etr_vs_eta_fig = None
    kc_with_fit_fig = None
    if frequency == "D" and weather_file_path:
        weather_etr = ly.weather.WeatherETR(elevation, latitude, planting_date, harvest_date)
        weather_etr.set_output_directory(output_directory)
        weather_etr.load_data(weather_file_path)
        weather_etr.preprocess_data(start_date, end_date)
        weather_etr.calculate_daily_etr()

        weather_etr.df = eta_df.merge(
            weather_etr.df[["TIMESTAMP", "ETr"]], on="TIMESTAMP", how="left"
        )
        weather_etr.calculate_kc()
        eta_df = weather_etr.df
        if kc_fit == "fao56":
            eta_df["Kc_day_has_readings"] = eta_df["TIMESTAMP"].isin(observed_days)
        if eta_df["ETr"].notna().any():
            etr_vs_eta_fig = weather_etr.plot_etr_vs_eta()
            kc_with_fit_fig = weather_etr.plot_kc_with_fit(method=kc_fit)

    elif frequency != "D" and weather_file_path:
        print(
            Fore.YELLOW
            + "Warning: Weather data comparison is skipped because the lysimeter data "
            "is not aggregated to a daily timescale." + Style.RESET_ALL
        )

    elif frequency == "D" and not weather_file_path:
        print(
            Fore.YELLOW
            + "Warning: Weather data comparison is skipped because the weather data "
            "file path is not provided." + Style.RESET_ALL
        )

    # Generate and export the report
    report_generator.add_nse_summary(
        nse_detector.NSEcount, nse_detector.threshold, nse_detector.threshold_mm
    )
    report_generator.add_timescale_info(input_timescale, frequency)
    report_generator.add_calibration_info(
        lysimeter_type=calibration.lysimeter_type,
        calibration_factor=calibration.calibration_factor,
        alpha=calibration.alpha,
        beta=calibration.beta,
    )
    report_generator.add_ETa_Kc_info(
        planting_date, harvest_date, eta_df.get("ETr"), latitude, elevation
    )
    if kc_with_fit_fig is not None:
        report_generator.report_lines.append(f"Kc curve (ETa / alfalfa ETr): {kc_fit}")
        for row in kc_with_fit_fig.layout.meta["fits"]:
            report_generator.report_lines.extend(f"{key}: {val}" for key, val in row.items())
    report_str = report_generator.merge_report()
    if output_directory is not None:
        report_generator.export_report(output_directory)
        ly.utils.export_to_csv(eta_df, output_directory)

    return (
        eta_df,
        nse_fig,
        eta_fig,
        cumulative_eta_fig,
        etr_vs_eta_fig,
        kc_with_fit_fig,
        report_str,
    )


def main():
    parser = argparse.ArgumentParser(description="Run the lysimeter analysis.")

    parser.add_argument(
        "--data_directory",
        type=str,
        required=True,
        help="The directory containing the lysimeter data files (.dat) to process.",
    )
    parser.add_argument(
        "--output_directory",
        type=str,
        required=True,
        help="Directory for exports, or None for in-memory results only.",
    )
    parser.add_argument(
        "--calibration_file",
        type=str,
        help="The path to the calibration coefficients CSV file.",
        default=None,
    )
    parser.add_argument(
        "--input_timescale",
        type=str,
        required=True,
        help="The timescale of the input data (e.g., Min15).",
    )
    parser.add_argument(
        "--manual_nse_file_path",
        type=str,
        help="Path to the CSV file containing manually defined NSEs.",
        default=None,
    )
    parser.add_argument(
        "--frequency",
        type=str,
        help="The frequency to aggregate the data (e.g., H for hourly, D for daily).",
        default=None,
    )
    parser.add_argument(
        "--lysimeter_type", type=str, help="The type of lysimeter (SL or LL).", default=None
    )
    parser.add_argument(
        "--custom_alpha",
        type=float,
        help="Custom alpha value for load cell calibration (kg/mV/V).",
        default=None,
    )
    parser.add_argument(
        "--custom_beta",
        type=float,
        help="Custom beta value for load cell calibration (surface area in m²).",
        default=None,
    )
    thresholds = parser.add_mutually_exclusive_group()
    thresholds.add_argument(
        "--threshold_mm", "--threshold-mm",
        type=float,
        help=f"Water gain threshold per input interval in mm (default {DEFAULT_THRESHOLD_MM}).",
    )
    thresholds.add_argument(
        "--threshold", type=float, help="Legacy event threshold in mV/V instead of mm.",
    )
    parser.add_argument(
        "--weather_file_path",
        type=str,
        help="Path to the weather data file for ETr calculation.",
        default=None,
    )
    parser.add_argument(
        "--planting_date",
        type=str,
        help="The lysimeter crop planting date in the format MM-DD-YYYY.",
        default=None,
    )
    parser.add_argument(
        "--harvest_date",
        type=str,
        help="The lysimeter crop harvest date in the format MM-DD-YYYY.",
        default=None,
    )
    parser.add_argument(
        "--latitude", type=float, help="The latitude of the lysimeter site.", default=38.0385
    )
    parser.add_argument(
        "--elevation",
        type=float,
        help="The elevation of the lysimeter site.",
        default=1274.064,
    )
    parser.add_argument(
        "--start_date",
        type=str,
        help="Optional start date to clip the analysis period (YYYY-MM-DD).",
        default=None,
    )
    parser.add_argument(
        "--end_date",
        type=str,
        help="Optional end date to clip the analysis period (YYYY-MM-DD).",
        default=None,
    )

    parser.add_argument("--kc_fit", choices=["fao56", "polynomial", "none"],
                        default="polynomial", help="Daily alfalfa-based Kc curve method.")
    args = parser.parse_args()

    run_analysis(**vars(args))


if __name__ == "__main__":
    main()
