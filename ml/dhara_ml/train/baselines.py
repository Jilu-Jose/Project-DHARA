"""Baselines B0-B3 (paper Table II)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from .stage3 import fit_head, predict

_R = [0.0, 64.5, 115.6, 204.5, 300.0]   # IMD 24h categories: heavy / very heavy / extremely heavy edges (mm)
_P = [0.02, 0.25, 0.50, 0.80, 0.95]
B2_FEATURES = ["rain_24h_mm", "rain_72h_mm", "api_mm", "forecast_rain_mm", "rain_pct"]


def b0_climatology(train: pd.DataFrame, target: pd.DataFrame, ycol: str) -> np.ndarray:
    """Event base rate per sub-basin and month, from training years only."""
    t = train.assign(m=pd.to_datetime(train["date"]).dt.month)
    rate = t.groupby(["subbasin_id", "m"])[ycol].mean().rename("p")
    k = target.assign(m=pd.to_datetime(target["date"]).dt.month).join(rate, on=["subbasin_id", "m"])
    return k["p"].fillna(float(train[ycol].mean())).to_numpy()


def b1_rule(rain_24h: np.ndarray, forecast_rain: np.ndarray) -> np.ndarray:
    return np.interp(np.maximum(rain_24h, forecast_rain), _R, _P)


def b2_head(Xtr, ytr, Xval, yval, **kw):
    return fit_head(Xtr, ytr, Xval, yval, B2_FEATURES, **kw)


class B3:
    """Gradient-boosted trees on the full feature set, isotonic-calibrated on validation."""

    def fit(self, Xtr, ytr, Xval, yval, seed=0):
        self.m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, random_state=seed).fit(Xtr, ytr)
        self.iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(self.m.predict_proba(Xval)[:, 1], yval)
        return self

    def predict(self, X):
        return self.iso.predict(self.m.predict_proba(X)[:, 1])
