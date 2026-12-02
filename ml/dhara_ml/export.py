"""Export the trained pipeline to the portable bundle consumed by the backend (docs/MODEL_BUNDLE.md) and validate it."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from .train.stage3 import Head

ALLOWED = {"runoff_pct", "rain_pct", "api_mm", "rain_24h_mm", "rain_72h_mm", "forecast_rain_mm", "soil_moisture_pct", "slope_deg"}


def build_bundle(heads: dict[int, Head], thresholds: dict, runoff_reference: dict | None = None, bias_correction: dict | None = None,
                 mode: str = "full", version: str | None = None, stage1: dict | None = None) -> dict:
    return {"schema": 1, "name": "dhara-stage3", "version": version or datetime.now(timezone.utc).strftime("%Y-%m-%d-a"),
            "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": mode, "thresholds": thresholds,
            "heads": {str(h): hd.to_bundle() for h, hd in heads.items()}, "runoff_reference": runoff_reference or {},
            "bias_correction": bias_correction or {}, "stage1": stage1}


def validate_bundle(b: dict) -> list[str]:
    """Returns a list of problems (empty == valid)."""
    errs = []
    if b.get("schema") != 1: errs.append("schema must be 1")
    if b.get("mode") not in ("full", "rainfall_only"): errs.append("mode must be full|rainfall_only")
    t = b.get("thresholds", {})
    if not (0 < t.get("watch", -1) < t.get("warning", -1) <= 1): errs.append("need 0 < watch < warning <= 1")
    if not b.get("heads"): errs.append("no heads")
    for h, hd in b.get("heads", {}).items():
        f = hd.get("features", [])
        if h not in ("1", "2"): errs.append(f"head key {h!r} must be '1' or '2'")
        bad = set(f) - ALLOWED
        if bad: errs.append(f"head {h}: unknown features {sorted(bad)}")
        if b.get("mode") == "rainfall_only" and "runoff_pct" in f: errs.append(f"head {h}: rainfall_only cannot use runoff_pct")
        for k in ("mean", "std", "coef"):
            if len(hd.get(k, [])) != len(f): errs.append(f"head {h}: {k} length != features")
        if any(s <= 0 for s in hd.get("std", [])): errs.append(f"head {h}: std must be > 0")
        iso = hd.get("isotonic", {})
        if len(iso.get("x", [])) != len(iso.get("y", [])) or not iso.get("x"): errs.append(f"head {h}: bad isotonic")
        elif np.any(np.diff(iso["x"]) < 0) or np.any(np.diff(iso["y"]) < 0): errs.append(f"head {h}: isotonic must be non-decreasing")
        if len(hd.get("bootstrap", [])) > 200: errs.append(f"head {h}: >200 bootstrap sets")
        for bs in hd.get("bootstrap", []):
            if len(bs["coef"]) != len(f): errs.append(f"head {h}: bootstrap coef length"); break
    if b.get("mode") == "full" and not b.get("runoff_reference"): errs.append("full mode needs runoff_reference")
    for s, q in b.get("runoff_reference", {}).items():
        if len(q) != 101 or np.any(np.diff(q) < 0): errs.append(f"runoff_reference[{s}] must be 101 non-decreasing quantiles"); break
    return errs


def write_bundle(b: dict, out_dir: Path, metrics: dict | None = None) -> Path:
    errs = validate_bundle(b)
    if errs:
        raise ValueError("invalid bundle: " + "; ".join(errs))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "model_bundle.json").write_text(json.dumps(b))
    if metrics is not None:
        from .evaluate.evaluate import write_metrics
        write_metrics(metrics, out_dir / "metrics.json")
    return out_dir / "model_bundle.json"
