# lysimeter_analysis/non_standard_events.py

from math import isfinite

import pandas as pd
import plotly.graph_objects as go
import os
from datetime import datetime
from .load_cell_calibration import LoadCellCalibration

DEFAULT_THRESHOLD_MM = 0.254  # One 0.01-inch rain gauge tip.


class NonStandardEvents:
    def __init__(self, dataframe=None, *, calibration_factor=None, threshold_mm=None, threshold=None):
        """
        Initializes the NonStandardEvents class with an optional dataframe.
        
        Args:
            dataframe (pd.DataFrame, optional): The DataFrame containing the cleaned and
            calibrated data. Defaults to None.
            calibration_factor: Millimeters per mV/V. Defaults to the LL preset.
            threshold_mm: Water-equivalent gain per interval, in mm.
            threshold: Legacy alternative in mV/V.
        """
        self.df = dataframe
        self.columns = None
        if calibration_factor is None:
            calibration_factor = LoadCellCalibration().get_calibration_factor("LL")
        if not isfinite(calibration_factor) or calibration_factor <= 0:
            raise ValueError("Calibration factor must be finite and positive.")
        self.calibration_factor = calibration_factor
        self.set_threshold(threshold, threshold_mm=threshold_mm)
        self.output_directory = None
        self.possible_columns = None  # New attribute for possible columns
        self.NSEcount = {}  # Attribute to store NSE counts
        self.manual_nse_df = None  # DataFrame for manually defined NSEs
        self.plotly_figure = None  # Attribute to store the Plotly figure

    def set_dataframe(self, dataframe):
        """Sets the dataframe to be used for NSE detection."""
        self.df = dataframe

    def set_possible_columns(self, possible_columns):
        """Sets the possible columns to check for NSEs."""
        self.possible_columns = possible_columns

    def set_threshold(self, threshold=None, *, threshold_mm=None):
        """Convert once per run. Positional thresholds retain their original mV/V units."""
        if threshold is not None and threshold_mm is not None:
            raise ValueError("Specify either threshold_mm (mm) or threshold (mV/V), not both.")
        if threshold is None:
            if threshold_mm is None:
                threshold_mm = DEFAULT_THRESHOLD_MM
            threshold = threshold_mm / self.calibration_factor
        else:
            threshold_mm = threshold * self.calibration_factor
        if not all(isfinite(x) and x >= 0 for x in (threshold, threshold_mm)):
            raise ValueError("Event threshold must be finite and nonnegative.")
        self.threshold = threshold
        self.threshold_mm = threshold_mm

    def set_output_directory(self, output_directory):
        """Sets the output directory for saving plots and results."""
        self.output_directory = output_directory

    def load_manual_nse(self, file_path):
        """
        Loads a CSV file containing manually defined NSE events.
        
        Args:
            file_path (str): Path to the CSV file.
        """
        events = pd.read_csv(file_path)
        for col in ("Event Type", "Start Datetime", "Stop Datetime"):
            if col not in events or events[col].isna().any():
                raise ValueError(f"Manual event file needs a nonempty '{col}' column.")
        for col in ("Start Datetime", "Stop Datetime"):
            events[col] = pd.to_datetime(events[col], format="mixed")
        if (events["Start Datetime"] > events["Stop Datetime"]).any():
            raise ValueError("A manual event ends before it starts.")
        self.manual_nse_df = events

    def _select_columns(self):
        """Selects columns for NSE detection based on the possible columns provided."""
        columns_to_check = []
        for col in self.possible_columns:
            if col in self.df.columns:
                columns_to_check.append(col)
        
        if not columns_to_check:
            raise ValueError(
                "None of the expected columns for NSE detection were found."
                )
        
        self.columns = columns_to_check

    def detect_nse(self):
        """
        Detects non-standard events (NSEs) based on manually defined events first, 
        and then applies auto-detection based on sharp increases in the specified 
        columns.
        
        Returns:
            pd.DataFrame: A DataFrame with additional columns indicating NSEs and their 
            type.
        """
        self._select_columns()  # Ensure columns are selected before detecting NSEs
        
        # All cells share the manual event intervals. Label each interval once.
        labels = pd.Series(None, index=self.df.index, dtype=object)
        if self.manual_nse_df is not None:
            times = self.df["TIMESTAMP"]
            events = self.manual_nse_df
            events = events[(events["Stop Datetime"] >= times.min()) &
                            (events["Start Datetime"] <= times.max())]
            for _, event in events.iterrows():
                mask = times.between(event["Start Datetime"], event["Stop Datetime"])
                name = str(event["Event Type"])
                old = labels[mask]
                labels.loc[mask] = (old + ", " + name).fillna(name)

        for column in self.columns:
            self.df[f'{column}_deltaMVV'] = self.df[column].diff()
            self.df[f'{column}_NSE'] = labels.notna().astype(int)
            self.df[f'{column}_NSE_Type'] = labels.copy()

            # Now apply auto-detection, but only where no manual NSE is already flagged
            auto_detect_mask = (
                (self.df[f'{column}_deltaMVV'] > self.threshold) & 
                (self.df[f'{column}_NSE'] == 0)
            )
            self.df.loc[auto_detect_mask, f'{column}_NSE'] = 1
            self.df.loc[auto_detect_mask, f'{column}_NSE_Type'] = 'auto-detected'

            # Store the NSE count in the dictionary
            self.NSEcount[column] = self.df[f'{column}_NSE'].sum()

        return self.df

    def plot_nse(self):
        """
        Creates an interactive Plotly plot highlighting NSEs, colors points by NSE 
        types, and returns the figure.
        
        Returns:
            plotly.graph_objects.Figure: The Plotly figure object.
        """
        # Interactive Plotly Plot
        fig = go.Figure()

        for idx, column in enumerate(self.columns):
            # Plot original data
            fig.add_trace(go.Scatter(x=self.df['TIMESTAMP'], 
                                     y=self.df[column], 
                                     mode='lines', 
                                     name=column)
                                     )

            # Highlight NSEs with different colors based on NSE types
            nse_points = self.df[self.df[f'{column}_NSE'] == 1]
            
            # Extract unique NSE types
            nse_types = nse_points[f'{column}_NSE_Type'].unique()
            
            # Assign a color for each unique NSE type; add more colors if needed
            colors = ['red', 'blue', 'green', 'orange', 'purple', 'cyan'] 
            color_map = {
                nse_type: colors[i % len(colors)] for i, nse_type in enumerate(
                nse_types
                )
                }

            for nse_type in nse_types:
                type_mask = nse_points[f'{column}_NSE_Type'] == nse_type
                fig.add_trace(go.Scatter(
                    x=nse_points['TIMESTAMP'][type_mask],
                    y=nse_points[column][type_mask],
                    mode='markers',
                    name=f'{nse_type} ({column})',
                    marker=dict(color=color_map[nse_type], size=7)
                ))

        fig.update_layout(
            title='Time Series with NSEs Highlighted by Type',
            xaxis_title='Timestamp',
            yaxis_title='mV/V',
            template='plotly_white'
        )

        # Store the figure as a class attribute
        self.plotly_figure = fig

        # Optionally save the plot to an HTML file (comment this out if not needed)
        if self.output_directory:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename_html = os.path.join(
                self.output_directory, f"NSE_plot_{timestamp}.html"
                )
            fig.write_html(output_filename_html)
            print(f"Interactive NSE plot saved to {output_filename_html}")

        # Return the Plotly figure
        return fig

