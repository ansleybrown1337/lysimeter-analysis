"""Estimate a four-stage seasonal curve for daily alfalfa-based ETa/ETr."""
import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution


def fit_kc_curve(series, start, end):
    """Return a daily fitted Series and a summary. Days are elapsed since planting."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    span = (end - start).days
    if not 28 <= span <= 366:
        raise ValueError("Choose a single crop cycle spanning 28 to 366 elapsed days.")
    observed = series.sort_index().loc[start:end]
    observed = observed[np.isfinite(observed)]
    days = (observed.index - start).days.to_numpy()
    y = observed.to_numpy(dtype=float)
    if (len(y) < 20 or len(np.unique(days)) != len(days)
            or days[0] > 6 or days[-1] < span - 6):
        raise ValueError("Need 20 distinct daily values with data in the first and last weeks.")
    if np.ptp(y) < 1e-8:
        raise ValueError("Constant Kc cannot identify growth stages.")

    def design(t, knots):
        a, b, c = knots
        rise = np.clip((t - a) / (b - a), 0, 1)
        fall = np.clip((t - c) / (span - c), 0, 1)
        return np.column_stack((1 - rise, rise - fall, fall))

    def objective(knots):
        # For fixed dates the three levels are linear regression coefficients.
        if min(np.diff([0, *knots, span])) < 7:
            return np.inf
        counts = np.diff([0, *np.searchsorted(days, knots), len(days)])
        if min(counts) < 4:
            return np.inf
        x = design(days, knots)
        levels = np.linalg.lstsq(x, y, rcond=None)[0]
        initial, mid, final = levels
        if min(levels) < 0 or mid <= initial or mid <= final:
            return np.inf
        return np.mean((x @ levels - y) ** 2)

    # Search integer days so missing observations never compress the time axis.
    bounds = [(7, span - 21), (14, span - 14), (21, span - 7)]
    result = differential_evolution(
        objective, bounds, integrality=True, seed=42, polish=False,
        x0=np.rint(np.array([0.25, 0.5, 0.75]) * span),
        maxiter=80, tol=1e-7,
    )
    if not np.isfinite(result.fun):
        raise ValueError("No supported rise, plateau and decline. Check coverage and crop dates.")
    knots = result.x.astype(int)
    levels = np.linalg.lstsq(design(days, knots), y, rcond=None)[0]
    dates = pd.date_range(start, end)
    fitted = pd.Series(design(np.arange(span + 1), knots) @ levels, index=dates)
    summary = dict(zip(["Development starts", "Mid-season starts", "Late season starts"],
                       [str(dates[i].date()) for i in knots]))
    summary.update(dict(zip(["Kc initial", "Kc mid", "Kc end"], levels.tolist())))
    summary.update({"Days used": len(y), "RMSE": float(np.sqrt(result.fun))})
    if not result.success:
        summary["Warning"] = "Search limit reached. Treat this fit as provisional."
    elif min(np.diff([0, *knots, span])) == 7:
        summary["Warning"] = "A stage reached the seven-day minimum. Review the transition dates."
    return fitted, summary
