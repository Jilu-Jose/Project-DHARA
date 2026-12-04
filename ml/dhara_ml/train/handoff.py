"""Hindcast-Forecast LSTM with state handoff and CMAL head (Stage 1) — PyTorch.

Replaces the previous config that referenced a non-existent NeuralHydrology model name
(`handoff_forecast_lstm` is not in the stock NH modelzoo). Architecture preserved:
  hindcast encoder LSTM(128) over 365 observed days -> state handoff MLP (tanh)
  forecast decoder LSTM(128) over H future days driven by genuine IFS forecast inputs
  CMAL head (J=3 mixture components) per forecast step, NSE/KGE evaluation.

All CMAL math mirrors dhara_ml.train.cmal.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn


class CMALHead(nn.Module):
    """Countable mixture of asymmetric Laplacians, J components, per forecast step."""

    def __init__(self, n_in: int, n_steps: int, j: int = 3):
        super().__init__()
        self.j, self.n_steps = j, n_steps
        self.net = nn.Linear(n_in, n_steps * (3 * j - 1))  # pi(J) mu(J) lam(J) tau(J-1, logit)

    def forward(self, x):
        o = self.net(x).reshape(*x.shape[:-1], self.n_steps, 3 * self.j - 1)
        pi = torch.softmax(o[..., : self.j], dim=-1)
        mu = torch.nn.functional.softplus(o[..., self.j : 2 * self.j])
        lam = torch.nn.functional.softplus(o[..., 2 * self.j : 3 * self.j]) + 1e-3
        tau = torch.sigmoid(o[..., 3 * self.j :]).repeat_interleave(1, dim=-1)
        if tau.shape[-1] < self.j:  # pad J-1 logits to J (last fixed 0.5)
            pad = torch.full_like(tau[..., :1], 0.0)
            tau = torch.cat([tau, pad], dim=-1)
        tau = 0.05 + 0.9 * torch.sigmoid(tau)  # keep in (0.05, 0.95)
        return pi, mu, lam, tau


def cmal_nll(q, pi, mu, lam, tau, eps=1e-8):
    """AL negative log-likelihood summed over the mixture (paper Eq. 20)."""
    q = q[..., None]
    rho = (q - mu) * (tau - (q < mu).float())
    pdf = (tau * (1 - tau) / lam) * torch.exp(-rho / lam)
    mix = (pi * pdf).sum(-1)
    return -torch.log(mix + eps).mean()


class HandoffForecastLSTM(nn.Module):
    def __init__(self, n_hindcast_feats: int, n_forecast_feats: int, n_static: int,
                 hidden: int = 128, j: int = 3, n_steps: int = 2, dropout: float = 0.2):
        super().__init__()
        self.hindcast = nn.LSTM(n_hindcast_feats, hidden, batch_first=True)
        self.handoff_h = nn.Sequential(nn.Linear(hidden + n_static, hidden), nn.Tanh())
        self.handoff_c = nn.Sequential(nn.Linear(hidden + n_static, hidden), nn.Tanh())
        self.forecast = nn.LSTM(n_forecast_feats, hidden, batch_first=True)
        self.static_proj = nn.Linear(n_static, hidden)
        self.head = CMALHead(2 * hidden, n_steps, j)
        self.drop = nn.Dropout(dropout)

    def forward(self, x_h, x_f, x_s):
        _, (h, c) = self.hindcast(x_h)
        h0 = self.handoff_h(torch.cat([h[-1], x_s], dim=-1)).unsqueeze(0)
        c0 = self.handoff_c(torch.cat([c[-1], x_s], dim=-1)).unsqueeze(0)
        out_f, _ = self.forecast(x_f, (h0, c0))
        s = self.static_proj(x_s).unsqueeze(1).expand(-1, out_f.shape[1], -1)
        feats = self.drop(torch.cat([out_f, s], dim=-1))
        return self.head(feats[:, -1, :])  # predict last n steps via head over final state
