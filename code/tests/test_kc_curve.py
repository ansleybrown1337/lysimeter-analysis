"""Regression tests for calendar-day, alfalfa-based seasonal fits."""
import unittest

import numpy as np
import pandas as pd

from lysimeter_analysis.kc_curve import fit_kc_curve
from lysimeter_analysis.weather import WeatherETR


class TestKcCurve(unittest.TestCase):
    def setUp(self):
        self.dates = pd.date_range("2022-05-01", periods=151)
        self.knots = [24, 62, 112]
        self.y = pd.Series(np.interp(np.arange(151), [0, *self.knots, 150],
                                     [.25, .25, 1.05, 1.05, .4]), index=self.dates)

    def test_recovers_known_curve_across_gap(self):
        obs = self.y.drop(self.dates[35:41])
        fitted, stats = fit_kc_curve(obs, self.dates[0], self.dates[-1])
        np.testing.assert_allclose(fitted, self.y, atol=1e-8)
        self.assertEqual(stats["Days used"], 145)
        for key, day in zip(["Development starts", "Mid-season starts", "Late season starts"],
                            self.knots):
            self.assertEqual(stats[key], str(self.dates[day].date()))

    def test_unsupported_seasons(self):
        for values in (self.y.iloc[20:], self.y.iloc[:-20], self.y * 0, self.y.iloc[::12]):
            with self.assertRaises(ValueError):
                fit_kc_curve(values, self.dates[0], self.dates[-1])

    def test_plot_options_and_invalid_reference_days(self):
        w = WeatherETR(planting_date=self.dates[0], harvest_date=self.dates[-1])
        w.df = pd.DataFrame({"TIMESTAMP": self.dates, "cell_Kc": self.y.values,
                             "ETr": 5., "Kc_day_has_readings": True})
        w.df.loc[4, "ETr"] = 0.
        w.df.loc[6, "Kc_day_has_readings"] = False
        self.assertEqual(len(w.plot_kc_with_fit().data), 2)
        self.assertEqual(len(w.plot_kc_with_fit(method="none").data), 1)
        plot = w.plot_kc_with_fit(method="fao56")
        self.assertEqual(plot.layout.meta["fits"][0]["Days used"], 149)
        np.testing.assert_allclose(w.df.cell_Kc_fao56, self.y)
        np.testing.assert_array_equal(w.df.cell_Kc, self.y)
        w.planting_date = None
        self.assertIn("Fit skipped", w.plot_kc_with_fit(method="fao56").layout.meta["fits"][0]["Warning"])
