"""Rainfall features (paper Eqs. 3, 8-11) in pure numpy/pandas."""
from __future__ import annotations
import numpy as np
import pandas as pd


def zonal_mean_numpy(field: np.ndarray, weights: np.ndarray) -> float:
    """Eq. 3 with explicit overlap areas: sum(a_i x_i) / sum(a_i). Production uses exactextract (dhara_ml.geo.zonal)."""
    w = np.asarray(weights, float)
    return float((w * np.asarray(field, float)).sum() / w.sum())


def rolling_totals(daily: pd.Series, windows=(1, 3)) -> pd.DataFrame:
    """Eq. 8 on a daily series (24 h and 72 h totals ending on each day)."""
    return pd.DataFrame({f"rain_{24 * w}h_mm": daily.rolling(w, min_periods=w).sum() for w in windows})


def api(daily: pd.Series, rho: float = 0.85) -> pd.Series:
    """Eq. 9: A_d = rho * A_{d-1} + R_d  (0<rho<1; tune rho on validation years)."""
    out, prev = np.empty(len(daily)), 0.0
    for i, r in enumerate(daily.to_numpy(float)):
        prev = rho * prev + (0.0 if np.isnan(r) else r)
        out[i] = prev
    return pd.Series(out, index=daily.index)


class Percentiler:
    """Eqs. 10 and 21: empirical CDF per key (sub-basin[, month]) fitted on reference years only."""

    def __init__(self):
        self.ref: dict = {}

    def fit(self, values: pd.Series, keys: pd.DataFrame | pd.Series) -> "Percentiler":
        k = keys if isinstance(keys, pd.Series) else keys.apply(tuple, axis=1)
        for key, g in values.groupby(k):
            self.ref[key] = np.sort(g.to_numpy(float))
        return self

    def transform_one(self, x, key) -> np.ndarray:
        r = self.ref[key]
        return np.searchsorted(r, np.asarray(x, float), side="right") / len(r)


def lag_smap(smap: pd.Series, days: int = 3) -> pd.Series:
    """The model never sees SMAP newer than `days` days (training == operation)."""
    return smap.shift(days)


class Standardizer:
    """Eq. 11, fitted on TRAIN rows only."""

    def fit(self, X: np.ndarray) -> "Standardizer":
        self.mean = np.asarray(X, float).mean(0)
        self.std = np.asarray(X, float).std(0)
        self.std = np.where(self.std < 1e-12, 1.0, self.std)
        return self

    def transform(self, X):
        return (np.asarray(X, float) - self.mean) / self.std
