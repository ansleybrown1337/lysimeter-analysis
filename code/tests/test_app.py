"""Exercise Streamlit reruns with the public example and in-memory uploads."""

from datetime import date
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app" / "lysimeter_app.py"


def upload(key, name, values):
    source = BytesIO(b"TOA5,station\nTIMESTAMP,SM50_1_Avg\nTS,mV/V\n,Avg\n" + values)
    source.name = name
    source.file_id = key
    return source


class TestApp(unittest.TestCase):
    def test_example_and_reset(self):
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value["Readings"].iloc[0], 29908)
        threshold = app.number_input(key="threshold-mm-True")
        self.assertEqual(threshold.value, 0.254)
        self.assertIn("(mm)", threshold.label)
        self.assertIn("rain gauge", threshold.help)
        self.assertEqual(
            [w.value for w in app.date_input[:2]], [date(2022, 5, 15), date(2022, 10, 15)]
        )
        app.button[-1].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.success)
        df, *plots, report = app.session_state["results"]
        self.assertEqual(len(df), 154)
        self.assertTrue(all(plot is not None for plot in plots))
        self.assertIn("Readings retained: 14,784", report)
        self.assertIn("Water gain threshold per input interval: 0.254 mm", report)
        self.assertIn("Daily rows with ETr: 154 of 154", report)
        self.assertEqual(plots[-1].layout.meta["method"], "fao56")
        self.assertEqual(len(plots[-1].layout.meta["fits"]), 2)
        self.assertIn("Development starts", report)
        self.assertEqual(df.filter(regex="_Kc_fao56$").shape, (154, 2))
        # November 2021 LL calibration and a 0.254 mm event threshold.
        for cell, expected in [("SM50_1_Avg", 729.61778130), ("SM50_2_Avg", 723.08157390)]:
            eta = df[cell + "_ETa"]
            self.assertAlmostEqual(eta.sum(), expected, places=6)
            np.testing.assert_allclose(eta.cumsum(), df[cell + "_Cumulative_ETa"])
            np.testing.assert_allclose(eta / df.ETr, df[cell + "_Kc"])
        app.date_input[1].set_value(date(2022, 5, 14)).run()
        self.assertTrue(app.error)
        self.assertFalse(app.success)
        app.button[1].click().run()
        self.assertFalse(app.error)
        self.assertEqual(app.date_input[1].value, date(2023, 1, 10))
        self.assertFalse(app.success)
        app.button[0].click().run()
        self.assertFalse(app.date_input)
        self.assertFalse(app.exception)

    def test_multi_year_upload(self):
        files = [
            upload("a", "logger_Min5.dat", b"2010-01-01 00:00,3\n2010-01-01 00:05,2\n"),
            upload("b", "other_Min5.dat", b"2025-05-02 00:00,2\n2025-05-02 23:55,1\n"),
        ]

        def inputs(label, **kwargs):
            return files if kwargs.get("accept_multiple_files") else None

        with patch("streamlit.file_uploader", side_effect=inputs):
            app = AppTest.from_file(str(APP), default_timeout=20).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.date_input[0].value, date(2010, 1, 1))
            self.assertEqual(app.date_input[1].value, date(2025, 5, 2))
            self.assertEqual(app.selectbox[0].value, "Min5")
            app.date_input[0].set_value(date(2025, 5, 2)).run()
            app.number_input(key="threshold-mm-False").set_value(0.5).run()
            app.selectbox(key="cell-False").set_value("SL").run()
            self.assertEqual(app.number_input(key="threshold-mm-False").value, 0.5)
            app.button[-1].click().run()
            self.assertTrue(app.success)
            report = app.session_state["results"][-1]
            self.assertIn("Readings retained: 2", report)
            self.assertIn("Water gain threshold per input interval: 0.5 mm", report)
            self.assertIn("Lysimeter Type: SL", report)
            self.assertNotIn("logger_Min5.dat", report)
            files.clear()
            app.run()
            self.assertFalse(app.success)
            self.assertFalse(app.date_input)
