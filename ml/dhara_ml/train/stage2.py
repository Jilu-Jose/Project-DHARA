"""Stage 2: hydrological anomaly = percentile of predicted runoff against the sub-basin's simulated 2001-2014 runoff (Eqs. 21-22)."""
from __future__ import annotations
import numpy as np
from .cmal import sample_mixture

QPROBS = np.linspace(0, 1, 101)


class RunoffReference:
    """Per-sub-basin empirical CDF of simulated daily runoff over the reference period."""

    def __init__(self):
        self.sorted: dict[int, np.ndarray] = {}

    def fit(self, runoff_by_subbasin: dict[int, np.ndarray]) -> "RunoffReference":
        self.sorted = {int(k): np.sort(np.asarray(v, float)) for k, v in runoff_by_subbasin.items()}
        return self

    def percentile(self, sb: int, q) -> np.ndarray:
        r = self.sorted[int(sb)]
        return np.searchsorted(r, np.asarray(q, float), side="right") / len(r)

    def to_bundle(self) -> dict:
        return {str(k): np.quantile(v, QPROBS).round(5).tolist() for k, v in self.sorted.items()}


def percentile_samples(ref: RunoffReference, sb: int, samples: np.ndarray) -> np.ndarray:
    """u^(m) = F_s(q^(m)) for each of M samples (Eq. 22)."""
    return ref.percentile(sb, samples)


def mean_percentile_from_cmal(ref: RunoffReference, sb: int, pi, mu, lam, tau, n: int = 100, seed: int = 0) -> tuple[float, np.ndarray]:
    s = sample_mixture(pi[None], mu[None], lam[None], tau[None], n=n, rng=np.random.default_rng(seed))[0]
    u = percentile_samples(ref, sb, s)
    return float(u.mean()), u
