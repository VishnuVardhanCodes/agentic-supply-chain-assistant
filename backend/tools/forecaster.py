"""Deterministic SKU demand forecasting using SimpleExpSmoothing with NumPy fallback."""

from typing import Dict, Sequence
import numpy as np
from statsmodels.tsa.holtwinters import SimpleExpSmoothing


def forecast_sku_demand(quantities: Sequence[float], horizon: int = 7) -> Dict[str, float]:
    """
    Forecast SKU daily demand over `horizon` days.

    Uses statsmodels SimpleExpSmoothing when at least 10 observations are present,
    falling back to an exponentially weighted NumPy average for short series.
    Returns mu_d (mean daily demand), sigma_d (daily std dev), and forecast_horizon_total.
    """
    arr = np.asarray([max(0.0, float(x)) for x in quantities], dtype=float)
    if arr.size == 0:
        return {
            "mu_d": 10.0,
            "sigma_d": 2.5,
            "forecast_horizon_total": round(10.0 * horizon, 2),
        }

    if arr.size == 1:
        val = float(arr[0])
        return {
            "mu_d": round(max(0.5, val), 2),
            "sigma_d": round(max(0.5, val * 0.2), 2),
            "forecast_horizon_total": round(max(0.5, val) * horizon, 2),
        }

    sigma_d = float(np.std(arr, ddof=1)) if arr.size > 1 else max(0.5, float(arr[0]) * 0.2)
    sigma_d = max(0.5, sigma_d)

    mu_d: float
    if arr.size >= 10:
        try:
            model = SimpleExpSmoothing(arr, initialization_method="heuristic").fit(
                smoothing_level=0.25, optimized=False
            )
            fc = model.forecast(steps=horizon)
            mu_d = float(np.mean(fc))
        except Exception:
            weights = np.exp(np.linspace(-1.5, 0.0, arr.size))
            weights /= np.sum(weights)
            mu_d = float(np.sum(arr * weights))
    else:
        weights = np.exp(np.linspace(-1.5, 0.0, arr.size))
        weights /= np.sum(weights)
        mu_d = float(np.sum(arr * weights))

    mu_d = max(0.5, mu_d)
    return {
        "mu_d": round(mu_d, 2),
        "sigma_d": round(sigma_d, 2),
        "forecast_horizon_total": round(mu_d * horizon, 2),
    }
