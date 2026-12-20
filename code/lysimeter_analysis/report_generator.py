import os
from . import __version__
from datetime import datetime

class ReportGenerator:
    def __init__(self):
        self.report_lines = [f"Lysimeter Analysis {__version__}", ""]
        self.start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.report_compiled = False  # Flag to track if the report has been compiled

    def add_file_info(self, merged_files):
        self.report_lines.append("## Merged Files:")
        for file in merged_files:
            self.report_lines.append(f"- {file}")
        self.report_lines.append("")  # Add a blank line for spacing

    def add_nse_summary(self, nse_summary, threshold, threshold_mm=None):
        self.report_lines.append("## NSE Summary:")
        if threshold_mm is not None:
            self.report_lines.append(f"Water gain threshold per input interval: {threshold_mm:.10g} mm")
        self.report_lines.append(f"Threshold for NSE Detection: {threshold} mV/V")
        for column, count in nse_summary.items():
            self.report_lines.append(f"Load Cell Name: {column}:\nFlagged readings: {count}")
        self.report_lines.append("")  # Add a blank line for spacing

    def add_calibration_info(self, lysimeter_type, calibration_factor, alpha, beta):
        """
        Adds calibration information to the report.

        Args:
            lysimeter_type (str): The type of lysimeter (e.g., 'SL', 'LL', 'Custom').
            calibration_factor (float): The calibration factor in mm/mV/V.
            alpha (float): The alpha coefficient in kg/mV/V.
            beta (float): The beta coefficient in m².
        """
        self.report_lines.append("## Calibration Information:")
        self.report_lines.append(f"Lysimeter Type: {lysimeter_type}")
        self.report_lines.append(f"Calibration Factor: {calibration_factor} mm/mV/V")
        self.report_lines.append(
            f"Load Cell Conversion Coefficient (Alpha): {alpha} kg/mV/V"
        )
        self.report_lines.append(f"Effective Lysimeter Surface Area (Beta): {beta} m^2")

        # Static text for calibration assumptions and equation
        self.report_lines.append("")  # Add a blank line for spacing
        self.report_lines.append(
            "Calibration Factor Equation: alpha (kg / (mV/V)) * (1 m³ / 1000 kg) * "
            "(1 / beta m²) * (1000 mm / 1 m) = Calibration Factor (mm / (mV/V))"
        )
        self.report_lines.append(
            "Depth of water equation: DoW (mm) = (mV/V * Calibration Factor)"
        )
        self.report_lines.append("Assuming a water density of 1000 kg/m^3")
        self.report_lines.append("")  # Add a blank line for spacing

    def add_timescale_info(self, input_timescale, output_timescale):
        """
        Adds timescale information to the report.

        Args:
            input_timescale (str): The timescale of the input data (e.g., 'Min15').
            output_timescale (str): The timescale of the output data (e.g., 'Hourly').
        """
        self.report_lines.append("## Timescale Information:")
        self.report_lines.append(f"Input Data Timescale: {input_timescale}")
        self.report_lines.append(f"Output Data Timescale: {output_timescale or 'Original readings'}")
        self.report_lines.append("")  # Add a blank line for spacing

    def add_window(self, times, start, end, invalid):
        self.report_lines.extend([
            "## Analysis window",
            f"Requested dates (inclusive): {start or 'first available'} through "
            f"{end or 'last available'}",
            f"First reading: {times.min()}",
            f"Last reading: {times.max()}",
            f"Readings retained: {len(times):,}",
            f"Unreadable timestamps in matching files: {invalid:,}",
            "",
        ])

    def add_ETa_Kc_info(self, planting_date, harvest_date, etr=None, latitude=None, elevation=None):
        self.report_lines.extend([
            "## Evapotranspiration and crop coefficients",
            "ETa is derived from changes in lysimeter load cell readings.",
        ])
        if etr is None:
            self.report_lines.append("Reference ET and crop coefficients were skipped.")
        else:
            self.report_lines.extend([
                "ETr uses the ASCE tall reference calculation in pyfao56.",
                f"Weather station latitude (degrees): {latitude}",
                f"Weather station elevation (m): {elevation}",
                f"Daily rows with ETr: {etr.notna().sum()} of {len(etr)}",
                "Kc = ETa / ETr. Interpretation as a standard crop coefficient "
                "assumes non-limiting crop conditions.",
                f"Planting date for Kc plot: {planting_date or 'unspecified'}",
                f"Harvest date for Kc plot: {harvest_date or 'unspecified'}",
            ])
        self.report_lines.append("")

    def merge_report(self):
        """
        Returns the report as a single string.

        Returns:
        --------
        report_str : str
            The entire report as a single string, with each line separated by a newline 
            character.
        """
        if not self.report_compiled:
            self.report_lines.append("## Analysis Model Run Times")
            self.report_lines.append(f"Run Start Time: {self.start_time}")
            self.report_lines.append(
                f"Run End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            self.report_compiled = True

        report_str = "\n".join(self.report_lines)
        return report_str

    def export_report(self, output_directory, prefix="run_report"):
        """
        Exports the report to a text file.

        Args:
        -----
        output_directory : str
            The directory where the report file will be saved.
        prefix : str, optional
            The prefix for the report file name (default is "run_report").
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = os.path.join(
            output_directory, f"{prefix}_{timestamp}.txt"
        )

        # Get the full report as a string
        report_str = self.merge_report()

        # Write the report to a file
        with open(output_filename, 'w', encoding='utf-8') as f:
            f.write(report_str)

        print(f"Run report exported to {output_filename}")
