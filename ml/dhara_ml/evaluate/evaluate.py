"""Evaluation: builds metrics.json (docs/API_CONTRACT.md) from a test table of predictions.

Input DataFrame columns: date, subbasin_id, y, and one probability column per model id (A0, B0..B3, A1..A6).
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from . import metrics as M
from .stop_rule import stop_rule

NAMES = {"A0": "DHARA (A0)", "B0": "Climatology (B0)", "B1": "IMD rule (B1)", "B2": "Rainfall-only logistic (B2)", "B3": "Gradient boosting (B3)",
         "A1": "No IFS forecast", "A2": "Raw IMERG (no bias correction)", "A3": "No SMAP / API", "A4": "No Stage 1 (= B2)",
         "A5": "With MODIS snow cover", "A6": "Stage 1 without CAMELS-IND"}


def _nn(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else x


def evaluate_events(df: pd.DataFrame, thr: float, n_boot: int = 300) -> dict:
    ids = [c for c in NAMES if c in df.columns]
    y = df["y"].to_numpy()
    models, rel, pr, ci_all = [], {}, {}, {}
    for k in ids:
        p = df[k].to_numpy(float)
        s = M.scores(p, y, thr)
        csi_ci = M.block_bootstrap(lambda a, b: M.scores(a, b, thr)["csi"], p, y, df["date"], n=n_boot)
        bss_ci = M.block_bootstrap(lambda a, b: M.bss(a, b), p, y, df["date"], n=n_boot)
        ci_all[k] = {"csi": csi_ci, "bss": bss_ci}
        models.append({"id": k, "name": NAMES[k], "pod": _nn(s["pod"]), "far": _nn(s["far"]), "csi": _nn(s["csi"]), "bss": _nn(M.bss(p, y)),
                       "ece": _nn(M.ece(p, y)), "ci": {"csi": [_nn(csi_ci[0]), _nn(csi_ci[1])], "bss": [_nn(bss_ci[0]), _nn(bss_ci[1])]}})
        rel[k], pr[k] = M.reliability(p, y), M.pr_curve(p, y)
    return {"models": [m for m in models if m["id"] in ("A0", "B0", "B1", "B2", "B3")], "reliability": rel, "pr": pr,
            "_all": models, "_ci": ci_all}


def build_metrics(df: pd.DataFrame, thr: float = 0.5, stage1: dict | None = None, bias: dict | None = None,
                  model_version: str = "v1", n_boot: int = 300) -> dict:
    ev = evaluate_events(df, thr, n_boot)
    allm = {m["id"]: m for m in ev.pop("_all")}
    ci = ev.pop("_ci")
    a0 = allm.get("A0", {})
    ablation = [{"run": k, "name": NAMES[k], "csi": allm[k]["csi"], "bss": allm[k]["bss"],
                 "dcsi": None if None in (allm[k]["csi"], a0.get("csi")) else allm[k]["csi"] - a0["csi"]}
                for k in ("A1", "A2", "A3", "A4", "A5", "A6") if k in allm]
    d = pd.to_datetime(df["date"])
    subsets = []
    checks = [
        ("All test years", np.ones(len(df), bool)),
        ("Monsoon (Jun-Sep)", d.dt.month.between(6, 9).to_numpy()),
        ("Extreme-rain days (top 5% of rain_pct)", (df["rain_pct"] >= 0.95).to_numpy() if "rain_pct" in df else np.zeros(len(df), bool)),
        ("Excluding 2023", (d.dt.year != 2023).to_numpy() if (d.dt.year == 2023).any() else np.zeros(len(df), bool)),
        ("July 2023", ((d.dt.year == 2023) & (d.dt.month == 7)).to_numpy()),
    ]
    if "elev_mean_m" in df:
        el = df["elev_mean_m"].to_numpy(float)
        checks.extend([
            ("Elevation < 2000 m", el < 2000.0),
            ("Elevation 2000-3500 m", (el >= 2000.0) & (el <= 3500.0)),
            ("Elevation > 3500 m", el > 3500.0),
        ])
    for name, sel in checks:
        if sel.sum() and df["y"][sel].sum():
            s = M.scores(df["A0"].to_numpy()[sel], df["y"].to_numpy()[sel], thr)
            subsets.append({"name": name, "n": int(sel.sum()), **{k: _nn(v) for k, v in s.items()}})
    return {"available": True, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model_version": model_version,
            "test_period": f"{d.min().year}-{d.max().year}", "threshold": thr,
            "stage1": stage1 or {"median_nse": None, "median_kge": None, "nse_cdf": [], "kge_cdf": [], "groups": []},
            "events": ev, "ablation": ablation, "subsets": subsets,
            "bias_correction": bias or {"raw_rb": None, "corrected_rb": None},
            "stop_rule": stop_rule(ci) if "A0" in ci else {"passed": None, "detail": "no A0 predictions"}}


def write_metrics(m: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(m, indent=2, default=lambda o: None if o != o else float(o)))
