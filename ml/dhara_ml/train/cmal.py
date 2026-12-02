"""Countable mixture of asymmetric Laplacians (CMAL), the Stage-1 output head (paper Eqs. 17-19).

AL(q; mu, lam, tau) = tau(1-tau)/lam * exp(-rho_tau(q-mu)/lam),   rho_tau(u) = u (tau - 1[u<0]).
"""
from __future__ import annotations
import numpy as np


def rho(u: np.ndarray, tau: np.ndarray) -> np.ndarray:
    return u * (tau - (u < 0))


def al_pdf(q, mu, lam, tau):
    return tau * (1 - tau) / lam * np.exp(-rho(np.asarray(q) - mu, tau) / lam)


def al_cdf(q, mu, lam, tau):
    q = np.asarray(q, dtype=float)
    below = tau * np.exp(-(1 - tau) * (mu - q) / lam)
    above = 1 - (1 - tau) * np.exp(-tau * (q - mu) / lam)
    return np.where(q < mu, below, above)


def al_ppf(u, mu, lam, tau):
    """Inverse CDF. For u<tau: mu + lam/(1-tau) ln(u/tau); else mu - lam/tau ln((1-u)/(1-tau))."""
    u = np.clip(np.asarray(u, dtype=float), 1e-12, 1 - 1e-12)
    lo = mu + lam / (1 - tau) * np.log(u / tau)
    hi = mu - lam / tau * np.log((1 - u) / (1 - tau))
    return np.where(u < tau, lo, hi)


def mixture_pdf(q, pi, mu, lam, tau):
    """pi, mu, lam, tau: arrays (..., J). q: (...,)."""
    q = np.asarray(q)[..., None]
    return (np.asarray(pi) * al_pdf(q, mu, lam, tau)).sum(-1)


def mixture_cdf(q, pi, mu, lam, tau):
    q = np.asarray(q)[..., None]
    return (np.asarray(pi) * al_cdf(q, mu, lam, tau)).sum(-1)


def nll(q, pi, mu, lam, tau, eps: float = 1e-12) -> float:
    """Negative log-likelihood (paper Eq. 20)."""
    return float(-np.mean(np.log(mixture_pdf(q, pi, mu, lam, tau) + eps)))


def sample_mixture(pi, mu, lam, tau, n: int = 100, rng: np.random.Generator | None = None, clip_zero: bool = True) -> np.ndarray:
    """Draw `n` samples per row from mixture parameters of shape (N, J). Returns (N, n). Runoff is clipped at 0."""
    rng = rng or np.random.default_rng(0)
    pi, mu, lam, tau = (np.atleast_2d(np.asarray(a, dtype=float)) for a in (pi, mu, lam, tau))
    N, J = pi.shape
    cum = np.cumsum(pi / pi.sum(1, keepdims=True), axis=1)
    comp = (rng.random((N, n, 1)) > cum[:, None, :]).sum(-1).clip(max=J - 1)           # (N, n)
    idx = np.arange(N)[:, None]
    s = al_ppf(rng.random((N, n)), mu[idx, comp], lam[idx, comp], tau[idx, comp])
    return np.clip(s, 0, None) if clip_zero else s
