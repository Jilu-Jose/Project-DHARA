"""Forecast verification metrics (paper Eqs. 12-16, 30-36)."""
from __future__ import annotations
import numpy as np


def nse(obs, sim) -> float:
    obs, sim = np.asarray(obs, float), np.asarray(sim, float)
    d = ((obs - obs.mean()) ** 2).sum()
    return float("nan") if d == 0 else float(1 - ((obs - sim) ** 2).sum() / d)


def kge(obs, sim) -> float:
    obs, sim = np.asarray(obs, float), np.asarray(sim, float)
    if obs.std() == 0 or obs.mean() == 0 or sim.std() == 0:
        return float("nan")
    r = np.corrcoef(obs, sim)[0, 1]
    return float(1 - np.sqrt((r - 1) ** 2 + (sim.std() / obs.std() - 1) ** 2 + (sim.mean() / obs.mean() - 1) ** 2))


def contingency(p, y, thr):
    pred = np.asarray(p) >= thr
    y = np.asarray(y).astype(bool)
    return int((pred & y).sum()), int((pred & ~y).sum()), int((~pred & y).sum()), int((~pred & ~y).sum())  # hits, FA, misses, CN


def scores(p, y, thr) -> dict:
    h, f, m, _ = contingency(p, y, thr)
    pod = h / (h + m) if h + m else float("nan")
    far = f / (h + f) if h + f else float("nan")
    csi = h / (h + f + m) if h + f + m else float("nan")
    return {"pod": pod, "far": far, "csi": csi}


def brier(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def bss(p, y, p_ref=None) -> float:
    """BSS = 1 - BS/BS_ref; reference defaults to the constant base rate."""
    y = np.asarray(y, float)
    ref = np.full_like(y, y.mean()) if p_ref is None else np.asarray(p_ref, float)
    b0 = brier(ref, y)
    return float("nan") if b0 == 0 else 1.0 - brier(p, y) / b0


def reliability(p, y, bins: int = 10) -> list[dict]:
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    return [{"p_mean": float(p[idx == b].mean()), "obs_freq": float(y[idx == b].mean()), "n": int((idx == b).sum())}
            for b in range(bins) if (idx == b).any()]


def pr_curve(p, y, n: int = 50) -> list[dict]:
    p, y = np.asarray(p, float), np.asarray(y).astype(bool)
    out = []
    for t in np.unique(np.quantile(p, np.linspace(0, 1, n))):
        pred = p >= t
        tp = int((pred & y).sum())
        out.append({"recall": tp / max(int(y.sum()), 1), "precision": tp / max(int(pred.sum()), 1) if pred.any() else 1.0})
    return sorted(out, key=lambda d: d["recall"])


def ece(p, y, bins: int = 10) -> float:
    r = reliability(p, y, bins)
    n = sum(b["n"] for b in r)
    return float(sum(b["n"] * abs(b["p_mean"] - b["obs_freq"]) for b in r) / n) if n else float("nan")


def block_bootstrap(fn, p, y, dates, n: int = 500, seed: int = 0, block: str = "week") -> tuple[float, float]:
    """95% CI of fn(p, y) resampling calendar blocks (weeks) to respect serial and spatial dependence (Sec. VII-A)."""
    import pandas as pd
    p, y = np.asarray(p), np.asarray(y)
    d = pd.to_datetime(pd.Series(dates))
    key = (d.dt.isocalendar().year.astype(int) * 100 + d.dt.isocalendar().week.astype(int)).to_numpy() if block == "week" else d.dt.to_period("M").astype(str).to_numpy()
    groups = {k: np.where(key == k)[0] for k in np.unique(key)}
    ks = list(groups)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = np.concatenate([groups[k] for k in rng.choice(ks, len(ks))])
        v = fn(p[idx], y[idx])
        if not np.isnan(v):
            vals.append(v)
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if vals else (float("nan"), float("nan"))


def cdf_points(values, n: int = 50) -> list[dict]:
    v = np.sort(np.asarray(values, float))
    v = v[~np.isnan(v)]
    if not len(v):
        return []
    qs = np.linspace(0, 1, n)
    return [{"x": float(np.quantile(v, q)), "y": float(q)} for q in qs]
