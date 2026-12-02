"""Loads the portable model bundle exported by `ml/` (see docs/MODEL_BUNDLE.md) and runs numpy-only inference."""
from __future__ import annotations
import json
import logging
from pathlib import Path
import numpy as np

log = logging.getLogger("dhara.bundle")
ALLOWED = {"runoff_pct", "rain_pct", "api_mm", "rain_24h_mm", "rain_72h_mm", "forecast_rain_mm", "soil_moisture_pct", "slope_deg"}


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


class Bundle:
    def __init__(self, raw: dict):
        if raw.get("schema") != 1:
            raise ValueError("unsupported bundle schema")
        self.raw = raw
        self.name, self.version, self.mode = raw["name"], raw["version"], raw["mode"]
        self.trained_at = raw.get("trained_at")
        self.thresholds = raw.get("thresholds", {"watch": 0.25, "warning": 0.5})
        self.heads = raw["heads"]
        for h, head in self.heads.items():
            bad = set(head["features"]) - ALLOWED
            if bad:
                raise ValueError(f"head {h}: unknown features {bad}")
            if not (len(head["features"]) == len(head["mean"]) == len(head["std"]) == len(head["coef"])):
                raise ValueError(f"head {h}: inconsistent lengths")
        self.runoff_reference = raw.get("runoff_reference", {})

    @classmethod
    def load(cls, model_dir: Path) -> "Bundle | None":
        f = Path(model_dir) / "model_bundle.json"
        if not f.exists():
            return None
        try:
            return cls(json.loads(f.read_text()))
        except Exception as e:  # a broken bundle must never take the service down: fall back to rule mode
            log.error("could not load bundle %s: %s", f, e)
            return None

    def needs(self, horizon: int) -> list[str]:
        return list(self.heads[str(horizon)]["features"])

    def predict(self, horizon: int, feats: dict[str, float]) -> tuple[float, float, float]:
        """Return (p, ci_low, ci_high) for one sub-basin. Raises KeyError if a needed feature is missing."""
        h = self.heads[str(horizon)]
        x = np.array([float(feats[k]) for k in h["features"]])
        z = (x - np.array(h["mean"])) / np.array(h["std"])
        iso = h["isotonic"]

        def one(intercept, coef):
            return float(np.interp(_sig(intercept + float(np.dot(coef, z))), iso["x"], iso["y"]))
        p = one(h["intercept"], h["coef"])
        boots = [one(b["intercept"], b["coef"]) for b in h.get("bootstrap", [])]
        if boots:
            lo, hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
            return p, min(lo, p), max(hi, p)
        return p, p, p
