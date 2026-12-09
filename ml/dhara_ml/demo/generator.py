"""Synthetic monsoon generator shared by the demo model build and the demo provider.

EVERYTHING in this module is fabricated data for a clearly-labelled offline demo
(DEMO_MODE=true). It imitates the shapes of the real pipeline — monsoon-season
rainfall, IFS-like noisy forecasts, SMAP-like soil moisture, a Stage-1-like runoff
and flood-event labels — so the production code path (features -> bundle heads ->
levels -> alerts) can be exercised end to end without credentials or downloads.
It is never used when DEMO_MODE is false.
"""
from __future__ import annotations
import numpy as np

# Monsoon climatology: wet-day probability and gamma scale (mm) per month
MONTH_WET = {1: 0.06, 2: 0.07, 3: 0.09, 4: 0.12, 5: 0.25, 6: 0.55, 7: 0.65, 8: 0.60, 9: 0.42, 10: 0.18, 11: 0.05, 12: 0.04}
MONTH_SCALE = {1: 3, 2: 3, 3: 4, 4: 5, 5: 7, 6: 13, 7: 22, 8: 19, 9: 11, 10: 5, 11: 3, 12: 3}


def _seed(*parts: int) -> int:
    h = 2166136261
    for p in parts:
        for c in str(int(p)):
            h = ((h ^ ord(c)) * 16777619) & 0xFFFFFFFF
    return h


def rng_for(*parts: int) -> np.random.Generator:
    return np.random.default_rng(_seed(*parts))


def daily_rain(rng: np.random.Generator, month: int, storm: float = 0.0) -> float:
    """One sub-basin-day of rainfall (mm). storm in [0, 1] multiplies intensity."""
    if rng.random() >= MONTH_WET.get(month, 0.05) * (1.0 + 0.5 * storm):
        return 0.0
    scale = MONTH_SCALE.get(month, 3.0)
    r = rng.gamma(0.9, scale) * float(np.exp(rng.normal(0, 0.25)))
    if storm > 0:
        r *= 1.0 + 4.5 * storm * rng.random()
    return float(min(r, 420.0))


def next_rain(sid: int, ordinal: int, storm: float = 0.0) -> float:
    """Deterministic rainfall for (sub-basin, day): the same value on every run."""
    from datetime import date
    return daily_rain(rng_for(sid, ordinal), date.fromordinal(ordinal).month, storm)


def synthetic_runoff_mm(basin_weight: float, rain_series: np.ndarray) -> float:
    """Stage-1-like runoff proxy: basin-specific response, 30-day memory (NOT a simple
    function of api/rain, so the hydrological stage carries information B2 lacks)."""
    rain = np.asarray(rain_series, float)
    r1 = rain[-1]
    r5 = rain[-5:].mean() if len(rain) >= 5 else rain.mean()
    r30 = rain[-30:].mean() if len(rain) >= 30 else rain.mean()
    return float(basin_weight * (0.40 * r1 + 0.35 * r5 + 0.25 * r30))


def synthetic_soil_pct(api_mm: float) -> float:
    return float(np.clip(32.0 + 0.55 * api_mm, 0.0, 100.0))


def demo_forecast_mm(true_rain: float, rng: np.random.Generator) -> float:
    """IFS-like forecast: multiplicative error around the (demo) true next-day rain."""
    return float(min(max(0.0, true_rain * rng.lognormal(0.0, 0.35)), 450.0))


def event_logit_h1(runoff_pct: float, rain_pct: float, fc_mm: float, soil_pct: float = 50.0) -> float:
    """Rare-event signal dominated by the Stage-1 runoff percentile (A0-only information)."""
    return (8.0 * runoff_pct + 2.0 * rain_pct + 1.2 * min(fc_mm, 120.0) / 120.0
            + 3.0 * runoff_pct ** 2 + 0.015 * (soil_pct - 50.0) - 11.6)


def event_logit_h2(runoff_pct: float, rain_pct: float, fc_mm: float, soil_pct: float = 50.0) -> float:
    return (5.0 * runoff_pct + 1.3 * rain_pct + 0.8 * min(fc_mm, 120.0) / 120.0
            + 2.0 * runoff_pct ** 2 + 0.010 * (soil_pct - 50.0) - 12.1)


def event_prob(logit: float) -> float:
    return float(1.0 / (1.0 + np.exp(-logit)))


def ecdf_quantiles(values: np.ndarray, n: int = 101) -> np.ndarray:
    v = np.sort(np.asarray(values, float))
    if len(v) == 0:
        return np.linspace(0.0, 1.0, n)
    return np.quantile(v, np.linspace(0.0, 1.0, n))


def pct_of(value: float, quantiles: np.ndarray) -> float:
    q = np.asarray(quantiles, float)
    return float(np.clip(np.interp(value, q, np.linspace(0.0, 1.0, len(q))), 0.0, 1.0))


def storm_days(seed: int = 1234, years=range(2019, 2025), n_per_year: int = 3) -> dict:
    """Fixed demo storm calendar: {ordinal: set(subbasin_ids hit)}."""
    from datetime import date
    rng = np.random.default_rng(seed)
    storms = {}
    for y in years:
        for _ in range(n_per_year):
            month = int(rng.choice([6, 7, 8, 9]))
            day = int(rng.integers(1, 28))
            try:
                d = date(y, month, day)
            except ValueError:
                continue
            n_hit = int(rng.integers(10, 20))
            hit = set(int(i) for i in rng.choice(np.arange(1, 40), size=n_hit, replace=False))
            storms[d.toordinal()] = hit
    return storms


def storm_impact(storms: dict, ordinal: int, sid: int) -> float:
    return 1.0 if sid in storms.get(ordinal, set()) else 0.0
