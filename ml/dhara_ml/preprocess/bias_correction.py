"""Empirical quantile-mapping bias correction of satellite rainfall (paper Eqs. 5-6), per sub-basin and month."""
from __future__ import annotations
import numpy as np
import pandas as pd

QGRID = np.linspace(0, 1, 101)


class QuantileMapper:
    """tilde R = F_ref^-1( F_sat(R) ), fitted per (sub-basin, month). Monotone, wet-day aware."""

    def __init__(self, wet_threshold: float = 0.1):
        self.wet = wet_threshold
        self.tables: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}

    def fit(self, df: pd.DataFrame, sat: str = "sat", ref: str = "ref", sb: str = "subbasin_id", date: str = "date") -> "QuantileMapper":
        d = pd.to_datetime(df[date])
        for (s, m), g in df.assign(_m=d.dt.month).groupby([sb, "_m"]):
            a, b = g[sat].to_numpy(float), g[ref].to_numpy(float)
            if len(g) < 20:
                continue
            self.tables[(int(s), int(m))] = (np.quantile(a, QGRID), np.quantile(b, QGRID))
        return self

    def apply_one(self, x: np.ndarray, sb: int, month: int) -> np.ndarray:
        t = self.tables.get((sb, month))
        x = np.asarray(x, dtype=float)
        if t is None:
            return x
        qs, qr = t
        # np.interp needs strictly increasing xp: collapse ties (many zeros) by using unique values
        xs, idx = np.unique(qs, return_index=True)
        xr = np.maximum.accumulate(qr[idx])
        out = np.interp(x, xs, xr)
        hi = x > xs[-1]   # linear extrapolation of the upper tail with slope 1 beyond the fitted range (keeps extremes)
        out = np.where(hi, xr[-1] + (x - xs[-1]), out)
        return np.clip(out, 0, None)

    def apply(self, df: pd.DataFrame, col: str = "sat", sb: str = "subbasin_id", date: str = "date") -> np.ndarray:
        out = np.empty(len(df))
        m = pd.to_datetime(df[date]).dt.month.to_numpy()
        s = df[sb].to_numpy()
        x = df[col].to_numpy(float)
        for (si, mi) in set(zip(s, m)):
            sel = (s == si) & (m == mi)
            out[sel] = self.apply_one(x[sel], int(si), int(mi))
        return out

    def to_bundle(self) -> dict:
        """Format of `bias_correction` in docs/MODEL_BUNDLE.md (quantile tables at 101 probabilities)."""
        out: dict = {}
        for (s, m), (qs, qr) in self.tables.items():
            out.setdefault(str(s), {})[str(m)] = {"sat": qs.round(4).tolist(), "ref": qr.round(4).tolist()}
        return out


def scale_subdaily(r: np.ndarray, daily_raw: float, daily_corrected: float) -> np.ndarray:
    """Eq. 6: scale half-hourly values so they sum to the corrected daily total; no-op on dry days."""
    r = np.asarray(r, dtype=float)
    return r * (daily_corrected / daily_raw) if daily_raw > 0 else r


def relative_bias(corrected: np.ndarray, ref: np.ndarray) -> float:
    """Eq. 7."""
    ref = np.asarray(ref, float)
    return float((np.asarray(corrected, float) - ref).sum() / ref.sum())
