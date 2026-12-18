# lysimeter_analysis/dat_file_merger.py
'''
Lysimeter data processing tool

Created by:
A.J. Brown
Agricultural Data Scientist
Colorado State University
Ansley.Brown@colostate.edu
5 April 2024

Description: This script loads all ".dat" files in the specified data directory that 
             contain the specified timescale in the filename, imports them into a pandas
             DataFrame, cleans the data, merges them together, and exports the merged 
             DataFrame as a CSV with a datetime in the filename to the specified output 
             directory.
'''

import csv
import os
import numpy as np
import pandas as pd
from colorama import Fore, Style, init
from datetime import datetime

# Initialize colorama for Windows (allows colored print statements)
init()

LOAD_CELLS = ("SM50_1_Avg", "SM50_2_Avg", "SM25_1_Avg", "SM25_2_Avg")
TIMESCALES = ("Min5", "Min15", "Min60", "Daily")


def matches_timescale(name, timescale):
    return name.lower().endswith(".dat") and timescale.lower() in name.lower()


def read_header(source):
    """Read just the four TOA5 header records from a binary stream."""
    rows = csv.reader(source.readline().decode("utf-8-sig") for _ in range(4))
    _, header, units, designations = rows
    if not header or header[0] != "TIMESTAMP" or len(header) != len(units):
        raise ValueError("Expected four header rows with TIMESTAMP first on row 2 "
                         "and a unit for each column on row 3.")
    if len(set(header)) != len(header):
        raise ValueError("Duplicate column names in the header.")
    return header, units, designations


def parse_timestamps(values):
    """Parse logger timestamps consistently across files, previews and chunks."""
    times = pd.to_datetime(values.astype(str), format="mixed", errors="coerce")
    if not pd.api.types.is_datetime64_dtype(times.dtype):
        raise ValueError("Use local logger times without time zone offsets.")
    return times


def inspect_timestamps(source, weather=False):
    """Read only timestamps for the upload preview. Leave the stream reusable."""
    source.seek(0)
    try:
        header, _, _ = read_header(source)
        if not weather and not set(header).intersection(LOAD_CELLS):
            raise ValueError("Expected a load cell column such as SM50_1_Avg or SM25_1_Avg.")
        frame = pd.read_csv(source, header=None, names=header, usecols=["TIMESTAMP"])
        times = parse_timestamps(frame["TIMESTAMP"])
        if not times.notna().any():
            raise ValueError("No valid timestamps found after the four header rows.")
        return times
    finally:
        source.seek(0)


def date_bounds(start_date=None, end_date=None):
    """Convert inclusive calendar dates to a half-open timestamp interval."""
    start = pd.Timestamp(start_date).normalize() if start_date is not None else None
    stop = None
    if end_date is not None:
        stop = pd.Timestamp(end_date).normalize() + pd.Timedelta(days=1)
    if start is not None and stop is not None and start >= stop:
        raise ValueError("Start date must be on or before the end date.")
    return start, stop


def in_window(times, start, stop):
    keep = times.notna()
    if start is not None:
        keep &= times >= start
    if stop is not None:
        keep &= times < stop
    return keep


class DatFileMerger:
    """
    A class to handle the loading, cleaning, merging, calibrating, and exporting of .dat
    files.
    """

    def __init__(self):
        self.data_directory = None
        self.output_directory = None
        self.calibration_file = None
        self.timescale = "Min15"
        self.dataframes = []
        self.headers_units = {}
        self.designations = []
        self.calibration_df = None
        self.merged_files = []
        self.invalid_timestamps = 0

    def set_data_directory(self, path):
        """Sets the data directory."""
        self.data_directory = path

    def set_output_directory(self, path):
        """Sets the output directory."""
        self.output_directory = path

    def set_calibration_file(self, path):
        """Sets the calibration file path and loads the calibration data if provided."""
        if path:
            self.calibration_file = path
            self._load_calibration_df()
        else:
            self.calibration_file = None
            self.calibration_df = None

    def set_timescale(self, timescale):
        """
        Sets the timescale to search for in filenames (e.g., 'Min15', 'Min5', 
        'Min60').
        """
        self.timescale = timescale

    def _load_calibration_df(self):
        """
        Loads the calibration coefficients from a CSV file if the calibration file is
        set.
        """
        if self.calibration_file:
            self.calibration_df = pd.read_csv(self.calibration_file, encoding='utf-8')
        else:
            self.calibration_df = None

    def _load_dat_files(self, start, stop):
        """Discard out-of-window records before cleaning sensors or merging."""
        self.dataframes.clear()
        self.merged_files.clear()
        self.invalid_timestamps = 0
        for file in sorted(os.listdir(self.data_directory)):
            if not matches_timescale(file, self.timescale):
                continue
            with open(os.path.join(self.data_directory, file), "rb") as source:
                header, units, self.designations = read_header(source)
                self.headers_units = dict(zip(header, units))
                with pd.read_csv(source, names=header, na_values=["NAN"],
                                 chunksize=25000, low_memory=False) as chunks:
                    for chunk in chunks:
                        times = parse_timestamps(chunk["TIMESTAMP"])
                        self.invalid_timestamps += int(times.isna().sum())
                        keep = in_window(times, start, stop)
                        if not keep.any():
                            continue
                        df = chunk.loc[keep].copy()
                        df["TIMESTAMP"] = times[keep]
                        for col in header[1:]:
                            df[col] = pd.to_numeric(df[col], errors="coerce")
                        self.dataframes.append(df)
                        if file not in self.merged_files:
                            self.merged_files.append(file)

    def _merge_dataframes(self):
        if not self.dataframes:
            raise ValueError(f"No valid readings in the selected dates. Check that "
                             f"the .dat filenames contain '{self.timescale}'.")
        df = pd.concat(self.dataframes, ignore_index=True)
        # Differencing and interpolation both require chronological positions.
        df.sort_values("TIMESTAMP", inplace=True, ignore_index=True)
        duplicates = df["TIMESTAMP"].duplicated()
        if duplicates.any():
            first = df.loc[duplicates, "TIMESTAMP"].iloc[0]
            raise ValueError(f"Duplicate timestamp {first}. Check for overlapping "
                             "files and run one lysimeter at a time.")
        return df

    def _calibrate_data(self, df):
        """
        Adds calibrated data columns to the DataFrame based on the calibration 
        equations.
        
        Args:
            df (pd.DataFrame): The DataFrame to add calibrated columns to.
        
        Returns:
            pd.DataFrame: The DataFrame with calibrated data.
        """
        if self.calibration_df is None:
            print(
                Fore.YELLOW + 
                "No calibration file provided. Proceeding without calibration." + 
                Style.RESET_ALL
            )
            return df  # Return the original dataframe if no calibration is applied

        for _, row in self.calibration_df.iterrows():
            coefficient = row['Coefficient']
            col_name = row['Col_Name']
            new_col_name = f"{col_name}_calibrated"

            if col_name not in df.columns:
                print(
                    Fore.CYAN + 
                    f"Warning: Coefficient column '{col_name}' not found in data."
                    "Proceeding without calibration for this column." + 
                    Style.RESET_ALL
                )
                continue

            if col_name == 'Q7_Rn_Avg':
                if new_col_name in df.columns:
                    continue  # Both wind coefficients refer to the same sensor.
                coefficients = self.calibration_df.set_index("Variable")["Coefficient"]
                speed = df["PVWspeed_Avg"]
                df[new_col_name] = np.where(
                    speed > 0,
                    coefficients["Q7_Rn_Plus"] * (1 + 0.066 * 0.2 * speed),
                    coefficients["Q7_Rn_Minus"] * (0.00174 * speed + 0.99755),
                ) * df[col_name]
            else:
                df[new_col_name] = df[col_name] * coefficient


        return df
    
    def get_merged_files(self):
        """
        Returns the list of files that were successfully merged.
        
        Returns:
            list: List of filenames that were merged.
        """
        return self.merged_files

    def clean_and_calibrated_data(self, start_date=None, end_date=None):
        """
        The main function to load, merge, clean, and calibrate data, and return the 
        processed DataFrame.
        
        Returns:
            pd.DataFrame: The cleaned and calibrated DataFrame, or just cleaned if 
            calibration is not applied.
        """
        self._load_dat_files(*date_bounds(start_date, end_date))
        merged_df = self._merge_dataframes()
        
        if self.calibration_df is not None:
            return self._calibrate_data(merged_df)
        else:
            return merged_df


    def export_to_csv(self, df):
        """
        Exports the processed DataFrame to a CSV file with the current datetime in the 
        filename.
        Includes units as the second row and designations as the third row.
        
        Args:
            df (pd.DataFrame): The DataFrame to export.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = os.path.join(
            self.output_directory, f"merged_data_{timestamp}.csv")
        
        # Create DataFrames for the units and designation rows
        units_row = pd.DataFrame([self.headers_units], index=["units"])
        
        # Adjust designations_row to match the merged_df columns
        designations_row = pd.DataFrame(
            [self.designations + [''] * (df.shape[1] - len(self.designations))], 
            index=["designations"], 
            columns=df.columns
            )
        
        # Concatenate the units and designations rows with the merged dataframe
        combined_df = pd.concat([units_row, designations_row, df], ignore_index=True)
        
        # Write to CSV
        combined_df.to_csv(output_filename, index=False)
        
        print(f"Merged data exported to {output_filename}")
