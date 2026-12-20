"""Regression tests for upload inspection, date boundaries and output consistency."""

from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from lysimeter_analysis.dat_file_merger import DatFileMerger, inspect_timestamps
from lysimeter_analysis.load_cell_calibration import LoadCellCalibration
from lysimeter_analysis.non_standard_events import NonStandardEvents
from lysimeter_analysis.run_analysis import run_analysis
from lysimeter_analysis.water_balance import WaterBalance

PUBLIC = Path(__file__).resolve().parents[2] / "public_data"
HEADER = b'TOA5,station\n"TIMESTAMP","SM50_1_Avg"\nTS,mV/V\n,Avg\n'


class TestCalibration(unittest.TestCase):
    def test_event_threshold_uses_active_calibration(self):
        with TemporaryDirectory() as directory:
            (Path(directory) / "gain_Min15.dat").write_bytes(
                HEADER + b"2022-01-01 00:00,0\n2022-01-01 00:15,0.002\n"
                b"2022-01-01 00:30,0.006\n2022-01-01 00:45,0.001\n"
            )
            cases = [
                ({"lysimeter_type": "LL"}, [0, 0, 1, 0]),
                ({"lysimeter_type": "SL"}, [0, 1, 1, 0]),
                ({"lysimeter_type": "SL", "threshold": 0.0034}, [0, 0, 1, 0]),
                ({"custom_alpha": 200, "custom_beta": 2, "threshold_mm": 0.5}, [0, 0, 0, 0]),
                ({"custom_alpha": 200, "custom_beta": 2, "threshold_mm": 0.2}, [0, 0, 1, 0]),
            ]
            for settings, expected in cases:
                with self.subTest(settings=settings):
                    frame, *_, report = run_analysis(directory, None, None, "Min15", **settings)
                    self.assertEqual(frame.SM50_1_Avg_NSE.tolist(), expected)
                    if settings.get("threshold_mm") == 0.5:
                        self.assertIn("Threshold for NSE Detection: 0.005 mV/V", report)

    def test_threshold_units_and_invalid_inputs(self):
        detector = NonStandardEvents()
        self.assertAlmostEqual(detector.threshold, 0.254 / 76.2)
        detector.set_threshold(0.0034)
        self.assertAlmostEqual(detector.threshold_mm, 0.25908)
        with self.assertRaisesRegex(ValueError, "either"):
            detector.set_threshold(0.0034, threshold_mm=0.254)
        for value in (-1, np.inf, np.nan):
            with self.subTest(value=value), self.assertRaises(ValueError):
                detector.set_threshold(threshold_mm=value)
        with self.assertRaisesRegex(ValueError, "surface area"):
            run_analysis(PUBLIC, None, None, "Min15", custom_alpha=100, custom_beta=0)

    def test_large_lysimeter_matches_calibration_pdf(self):
        for selection in ("LL", None):
            with self.subTest(selection=selection):
                calibration = LoadCellCalibration()
                self.assertAlmostEqual(calibration.get_calibration_factor(selection), 76.20)
                self.assertEqual((calibration.alpha, calibration.beta), (699.5922, 9.181))

    def test_small_and_custom_calibrations(self):
        calibration = LoadCellCalibration()
        self.assertAlmostEqual(calibration.get_calibration_factor("SL"), 368.538 / 2.341)
        calibration.set_alpha(684.694)
        calibration.set_beta(9.181)
        self.assertAlmostEqual(calibration.get_calibration_factor(), 684.694 / 9.181)


class TestWindow(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "a_Min15.dat"
        self.source.write_bytes(
            HEADER + b"2022-06-02 00:00:00,99\nbad,25\n2022-06-01 23:45:00,1.0\n"
        )
        (self.folder / "b_Min15.dat").write_bytes(
            HEADER + b"2022-05-31 23:45:00,44\n2022-06-01 00:00:00,1.1\n"
        )
        (self.folder / "unused_Min5.dat").write_bytes(b"unrelated")
        self.merger = DatFileMerger()
        self.merger.set_data_directory(self.folder)

    def test_inspection(self):
        stream = BytesIO(self.source.read_bytes())
        times = inspect_timestamps(stream)
        self.assertEqual(stream.tell(), 0)
        self.assertEqual(times.min(), pd.Timestamp("2022-06-01 23:45"))
        self.assertEqual(times.max(), pd.Timestamp("2022-06-02"))
        self.assertEqual(times.isna().sum(), 1)
        for source in (b"no header", HEADER, HEADER + b"bad,1\n"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                inspect_timestamps(BytesIO(source))

    def test_filter_before_calibration_and_reset_index(self):
        day = date(2022, 6, 1)
        self.merger.calibration_df = pd.DataFrame()
        with patch.object(
            self.merger, "_calibrate_data", side_effect=lambda x: x
        ) as calibrate:
            frame = self.merger.clean_and_calibrated_data(day, day)
        self.assertEqual(calibrate.call_count, 1)
        self.assertEqual(calibrate.call_args.args[0]["SM50_1_Avg"].tolist(), [1.1, 1.0])
        self.assertEqual(frame.index.tolist(), [0, 1])
        self.assertEqual(frame.TIMESTAMP.dt.hour.tolist(), [0, 23])
        self.assertEqual(self.merger.invalid_timestamps, 1)

    def test_repeated_loads_and_open_bounds(self):
        read = self.merger.clean_and_calibrated_data
        self.assertEqual(len(read()), 4)
        self.assertEqual(len(read(start_date="2022-06-02")), 1)
        self.assertEqual(self.merger.get_merged_files(), ["a_Min15.dat"])
        self.assertEqual(len(read(end_date="2022-06-01")), 3)
        with self.assertRaisesRegex(ValueError, "before"):
            read("2022-06-01", "2022-05-31")
        with self.assertRaisesRegex(ValueError, "No valid"):
            read("2024-01-01")
        with self.assertRaisesRegex(ValueError, "at least two"):
            run_analysis(self.folder, None, None, "Min15", start_date="2022-06-02")

    def test_overlap(self):
        (self.folder / "c_Min15.dat").write_bytes(self.source.read_bytes())
        with self.assertRaisesRegex(ValueError, "Duplicate timestamp"):
            self.merger.clean_and_calibrated_data()

    def test_no_outside_deltas_or_false_event_labels(self):
        events = self.folder / "events.csv"
        events.write_text(
            "Event Type,Start Datetime,Stop Datetime\n"
            "Rain,2022-05-31 23:45,2022-06-01 00:00\n"
            "Drain,2022-06-02 00:00,2022-06-02 01:00\n"
        )
        df, *_, report = run_analysis(
            self.folder,
            None,
            None,
            "Min15",
            manual_nse_file_path=events,
            lysimeter_type="LL",
            start_date="2022-06-01",
            end_date="2022-06-01",
        )
        self.assertEqual(len(df), 2)
        self.assertTrue(pd.isna(df["SM50_1_Avg_deltaMVV"].iloc[0]))
        self.assertEqual(df["SM50_1_Avg_NSE_Type"].dropna().tolist(), ["Rain"])
        self.assertIn("Last reading: 2022-06-01 23:45:00", report)
        self.assertIn("Readings retained: 2", report)


class TestOutput(unittest.TestCase):
    def test_unflagged_zero_bounds_interpolation(self):
        balance = WaterBalance()
        balance.df = pd.DataFrame({"cell_ETa_Raw": [0.02, 0.0, 0.0, 0.02, 0.02]})
        balance._interpolate_noisy_eta("cell_ETa_Raw")
        self.assertEqual(balance.df.cell_Noisy_Flag.tolist(), [0, 1, 0, 1, 0])
        np.testing.assert_allclose(balance.df.cell_ETa, [0.02, 0.01, 0.0, 0.01, 0.02])

        # A zero inside a manually or automatically flagged event cannot anchor the fit.
        balance.df["cell_NSE"] = [0, 0, 1, 0, 0]
        balance._interpolate_noisy_eta("cell_ETa_Raw")
        np.testing.assert_allclose(balance.df.cell_ETa, [0.02] * 5)

    def test_noisy_intervals_match_pointwise_loop(self):
        rng = np.random.default_rng(2022)
        raw = pd.Series(rng.choice([0.0, 1.0, -1.0, 2.0, 3.0, np.nan], size=400))
        balance = WaterBalance()
        balance.df = pd.DataFrame(
            {"cell_ETa_Raw": raw, "cell_NSE": rng.integers(2, size=len(raw))}
        )
        balance._interpolate_noisy_eta("cell_ETa_Raw")
        flagged = balance.df.cell_Noisy_Flag.to_numpy()
        expected = raw.to_numpy(copy=True)
        # Independent reference using the nearest unflagged nonnegative readings.
        for i in np.flatnonzero(flagged):
            left, right = i - 1, i + 1
            while left >= 0 and (flagged[left] or raw[left] < 0):
                left -= 1
            while right < len(raw) and (flagged[right] or raw[right] < 0):
                right += 1
            if left >= 0 and right < len(raw):
                for k in range(left + 1, right):
                    expected[k] = raw[left] + (raw[right] - raw[left]) / (right - left) * (
                        k - left
                    )
        np.testing.assert_array_equal(
            balance.df.cell_ETa, pd.Series(expected).ffill().bfill()
        )

    def test_weather_alignment_and_short_window(self):
        for day, covered in [("2022-03-05", False), ("2022-03-25", True)]:
            with self.subTest(day=day):
                df, _, _, _, comparison, kc, _ = run_analysis(
                    PUBLIC,
                    None,
                    None,
                    "Min15",
                    frequency="D",
                    lysimeter_type="LL",
                    weather_file_path=PUBLIC / "example_weather_data.dat",
                    start_date=day,
                    end_date=day,
                )
                self.assertEqual(len(df), 1)
                self.assertEqual(df.ETr.notna().all(), covered)
                self.assertEqual(comparison is not None, covered)
                if covered:
                    self.assertTrue(all(trace.mode == "markers" for trace in kc.data))

    def test_aggregation_interval(self):
        with self.assertRaisesRegex(ValueError, "smaller timescale"):
            run_analysis(
                PUBLIC,
                None,
                None,
                "Min15",
                frequency="5min",
                start_date="2022-07-01",
                end_date="2022-07-01",
            )
