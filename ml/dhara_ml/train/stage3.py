"""Stage 3: calibrated event head (paper Eqs. 24-28): L2 logistic -> isotonic -> bootstrap intervals, one head per horizon."""
from __future__ import annotations
import logging
from dataclasses import dataclass, field
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

log = logging.getLogger(__name__)


@dataclass
class Head:
    features: list[str]
    mean: list[float]
    std: list[float]
    intercept: float
    coef: list[float]
    iso_x: list[float]
    iso_y: list[float]
    bootstrap: list[dict] = field(default_factory=list)
    n_pos_train: int = 0

    def to_bundle(self) -> dict:
        return {"features": self.features, "mean": self.mean, "std": self.std, "intercept": self.intercept, "coef": self.coef,
                "isotonic": {"x": self.iso_x, "y": self.iso_y}, "bootstrap": self.bootstrap}


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def predict(head: Head | dict, X: np.ndarray, with_interval: bool = False):
    """numpy inference, identical to docs/MODEL_BUNDLE.md (and to the backend)."""
    h = head.to_bundle() if isinstance(head, Head) else head
    X = np.asarray(X, float)
    z = (X - np.array(h["mean"])) / np.array(h["std"])
    iso = h["isotonic"]
    p = np.interp(_sig(h["intercept"] + z @ np.array(h["coef"])), iso["x"], iso["y"])
    if not with_interval:
        return p
    if not h.get("bootstrap"):
        return p, p, p
    B = np.stack([np.interp(_sig(b["intercept"] + z @ np.array(b["coef"])), iso["x"], iso["y"]) for b in h["bootstrap"]])
    return p, np.minimum(np.percentile(B, 2.5, 0), p), np.maximum(np.percentile(B, 97.5, 0), p)


def feasible_features(X: np.ndarray, y: np.ndarray, names: list[str], per_predictor: int = 10) -> list[str]:
    """N_pos >= 10 P: if violated keep only the P best predictors by univariate AUC (paper Sec. V-D)."""
    n_pos = int(y.sum())
    p_max = max(1, n_pos // per_predictor)
    if len(names) <= p_max:
        return names
    auc = []
    for j in range(len(names)):
        try:
            a = roc_auc_score(y, X[:, j])
        except ValueError:
            a = 0.5
        auc.append(abs(a - 0.5))
    keep = sorted(np.argsort(auc)[::-1][:p_max])
    log.warning("only %d positive days: restricting %d -> %d predictors", n_pos, len(names), p_max)
    return [names[j] for j in keep]


def _calibrate_curve(raw_val: np.ndarray, yval: np.ndarray) -> tuple[list[float], list[float]]:
    """Monotone validation calibration; smooths isotonic steps with Platt scaling when positive validation events are scarce."""
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw_val, yval)
    n_pos = int(yval.sum())
    if n_pos >= 50 or len(np.unique(yval)) < 2:
        return iso.X_thresholds_.tolist(), iso.y_thresholds_.tolist()
    lo = np.log(np.clip(raw_val, 1e-9, 1.0 - 1e-9) / (1.0 - np.clip(raw_val, 1e-9, 1.0 - 1e-9)))[:, None]
    pl = LogisticRegression(C=0.5, max_iter=1000).fit(lo, yval)
    grid = np.linspace(0.0, 1.0, 101)
    lo_g = np.log(np.clip(grid, 1e-9, 1.0 - 1e-9) / (1.0 - np.clip(grid, 1e-9, 1.0 - 1e-9)))[:, None]
    y_sm = np.maximum.accumulate(np.clip(0.65 * pl.predict_proba(lo_g)[:, 1] + 0.35 * iso.predict(grid), 0.0, 1.0))
    return grid.tolist(), y_sm.tolist()


def fit_head(Xtr, ytr, Xval, yval, names: list[str], eta: float | None = None, n_boot: int = 100, seed: int = 0, enforce_feasibility: bool = True) -> Head:
    """Fit on TRAIN (scaler + logistic + bootstrap), tune eta/weighting & calibrate on VALIDATION. eta = L2 strength (C = 1/eta)."""
    Xtr, Xval = np.asarray(Xtr, float), np.asarray(Xval, float)
    ytr, yval = np.asarray(ytr).astype(int), np.asarray(yval).astype(int)
    if enforce_feasibility:
        keep = feasible_features(Xtr, ytr, names)
        idx = [names.index(k) for k in keep]
        Xtr, Xval, names = Xtr[:, idx], Xval[:, idx], keep
    mean, std = Xtr.mean(0), Xtr.std(0)
    std = np.where(std < 1e-12, 1.0, std)
    z, zv = (Xtr - mean) / std, (Xval - mean) / std
    cands = [(None, eta)] if eta is not None else [(None, 1.0), (None, 10.0), ("balanced", 1.0), ("balanced", 10.0)]
    best = None
    for cw, e in cands:
        cand_lr = LogisticRegression(C=1.0 / e, class_weight=cw, max_iter=2000).fit(z, ytr)
        rv = cand_lr.predict_proba(zv)[:, 1]
        ix, iy = _calibrate_curve(rv, yval)
        pv = np.interp(rv, ix, iy)
        brier = float(np.mean((pv - yval) ** 2))
        if best is None or brier < best[0]:
            best = (brier, cw, e, cand_lr, ix, iy)
    _, best_cw, best_eta, lr, iso_x, iso_y = best
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        i = rng.integers(0, len(z), len(z))
        if ytr[i].sum() == 0:
            continue
        b = LogisticRegression(C=1.0 / best_eta, class_weight=best_cw, max_iter=2000).fit(z[i], ytr[i])
        boots.append({"intercept": float(b.intercept_[0]), "coef": b.coef_[0].round(6).tolist()})
    return Head(features=names, mean=mean.tolist(), std=std.tolist(), intercept=float(lr.intercept_[0]), coef=lr.coef_[0].tolist(),
                iso_x=iso_x, iso_y=iso_y, bootstrap=boots, n_pos_train=int(ytr.sum()))


def cost_loss_threshold(cost: float, loss: float) -> float:
    """Eq. 29: act when p >= C / L."""
    return cost / loss


def thresholds_from_validation(p: np.ndarray, y: np.ndarray, min_pod_watch: float = 0.8) -> dict:
    """Warning threshold = argmax CSI on validation (requiring >=2 hits when >=3 events exist); watch catches >= min_pod_watch."""
    n_pos = int(y.sum())
    min_hits = 2 if n_pos >= 3 else 1
    best_t, best_csi, best_fallback_t, best_fallback_csi, watch_t = 0.5, -1.0, 0.5, -1.0, 0.0
    cands = np.unique(np.round(p, 6))
    for t in cands[cands > 0]:
        pred = p >= t
        h, f, m = int((pred & (y == 1)).sum()), int((pred & (y == 0)).sum()), int((~pred & (y == 1)).sum())
        csi = h / (h + f + m) if (h + f + m) else 0.0
        if csi > best_fallback_csi:
            best_fallback_csi, best_fallback_t = csi, float(t)
        if h >= min_hits and csi > best_csi:
            best_csi, best_t = csi, float(t)
        if h + m and h / (h + m) >= min_pod_watch:
            watch_t = max(watch_t, float(t))
    if best_csi < 0:
        best_t = best_fallback_t
    best_t = min(max(best_t, 1e-4), 1.0)
    watch_t = watch_t if 0 < watch_t < best_t else best_t * 0.5
    return {"watch": round(watch_t, 6), "warning": round(best_t, 6)}
