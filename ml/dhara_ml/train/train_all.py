"""Stage 2 + 3 + baselines + ablations on a feature table, then evaluation and export.

Feature table columns (one row per sub-basin x issue day): date, subbasin_id, rain_24h_mm, rain_72h_mm, api_mm, rain_pct, slope_deg
and, per horizon h: forecast_rain_mm_h{h}, y_h{h} (plus soil_moisture_pct and runoff_pct_h{h} in 'full' mode).
Default splits follow the paper: train 2001-2014, validate/calibrate 2015-2018, test 2019-2025.
"""
from __future__ import annotations
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from . import baselines as B
from .stage3 import fit_head, predict, thresholds_from_validation
from ..evaluate.evaluate import build_metrics
from ..export import build_bundle, write_bundle

log = logging.getLogger(__name__)
FULL = ["runoff_pct", "rain_pct", "api_mm", "forecast_rain_mm", "slope_deg", "soil_moisture_pct"]
RAINFALL_ONLY = ["rain_pct", "api_mm", "rain_24h_mm", "rain_72h_mm", "forecast_rain_mm", "slope_deg"]
# Feature ablations matching Technical Report Table 11 & IEEE Paper Table 6:
#   A1: No IFS forecast, A2: Raw IMERG (handled via raw_rain_* cols), A3: No SMAP/API,
#   A4: No Stage 1 (= B2), A5: With MODIS snow cover (+snow_cover_pct if present),
#   A6: Stage 1 without CAMELS-IND (uses runoff_pct_no_camels_h1 if present).
ABLATIONS = {"A1": ({"forecast_rain_mm"}, {}), "A3": ({"api_mm", "soil_moisture_pct"}, {})}


def split(df: pd.DataFrame, years=((2001, 2014), (2015, 2018), (2019, 2025))):
    y = df["date"].dt.year
    return [df[(y >= a) & (y <= b)] for a, b in years]


def horizon_frame(df: pd.DataFrame, h: int) -> pd.DataFrame:
    d = df.copy()
    if f"runoff_pct_h{h}" in d:
        d["runoff_pct"] = d[f"runoff_pct_h{h}"]
    d["forecast_rain_mm"] = d[f"forecast_rain_mm_h{h}"]
    d["y"] = d[f"y_h{h}"]
    return d.dropna(subset=["y"])


def _fit(tr, va, feats, **kw):
    return fit_head(tr[feats].to_numpy(), tr["y"].to_numpy(), va[feats].to_numpy(), va["y"].to_numpy(), feats, **kw)


def run(df: pd.DataFrame, out_dir: Path, horizons=(1, 2), n_boot: int = 100, seed: int = 0, runoff_reference: dict | None = None,
        bias_correction: dict | None = None, bias_metrics: dict | None = None, stage1_metrics: dict | None = None,
        model_version: str | None = None, eval_boot: int = 300, mode: str = "full",
        years=((2001, 2014), (2015, 2018), (2019, 2025)), seeds: tuple[int, ...] | None = None) -> dict:
    if mode not in ("full", "rainfall_only"):
        raise ValueError(f"mode must be 'full' or 'rainfall_only', got {mode!r}")
    seed_list = tuple(seeds) if seeds else (seed,)
    base_feats = FULL if mode == "full" else RAINFALL_ONLY
    heads, test_pred, thr = {}, None, None
    for h in horizons:
        d = horizon_frame(df, h)
        feats_h = [f for f in base_feats if f in d.columns]
        tr, va, te = split(d, years=years)
        for name, p in (("train", tr), ("validation", va), ("test", te)):
            if len(p) == 0:
                raise ValueError(f"empty {name} split for h={h} with years={years}")
            log.info("h=%d %s: %d rows, %d events", h, name, len(p), int(p["y"].sum()))
        head = _fit(tr, va, feats_h, n_boot=n_boot, seed=seed_list[0])
        heads[h] = head
        pva = predict(head, va[head.features].to_numpy())
        if h == 1:
            thr = thresholds_from_validation(pva, va["y"].to_numpy())
            keep_cols = ["date", "subbasin_id", "y", "rain_pct"] + (["elev_mean_m"] if "elev_mean_m" in te else [])
            preds = te[keep_cols].copy()
            preds["A0"] = predict(head, te[head.features].to_numpy())
            preds["B0"] = B.b0_climatology(tr, te, "y")
            preds["B1"] = B.b1_rule(te["rain_24h_mm"].to_numpy(), te["forecast_rain_mm"].to_numpy())
            b2 = B.b2_head(tr[B.B2_FEATURES].to_numpy(), tr["y"].to_numpy(), va[B.B2_FEATURES].to_numpy(), va["y"].to_numpy(), n_boot=0)
            preds["B2"] = predict(b2, te[b2.features].to_numpy())
            extra = [c for c in ("rain_24h_mm", "rain_72h_mm", "soil_moisture_pct") if c in d.columns]
            allf = list(dict.fromkeys(feats_h + extra))
            b3_preds = [B.B3().fit(tr[allf].to_numpy(), tr["y"], va[allf].to_numpy(), va["y"], s).predict(te[allf].to_numpy()) for s in seed_list]
            preds["B3"] = np.mean(b3_preds, axis=0)
            def _ablate(tr_df, va_df, te_df, col_feats):
                hd = _fit(tr_df, va_df, col_feats, n_boot=0)
                return predict(hd, te_df[hd.features].to_numpy())

            for run_id, (drop, flags) in ABLATIONS.items():
                feats = [f for f in allf if f not in drop]
                if feats and (feats != allf or flags):
                    preds[run_id] = _ablate(tr, va, te, feats)
            if mode == "full":
                preds["A4"] = preds["B2"]
            if "raw_rain_24h_mm" in d.columns and "raw_rain_pct" in d.columns:
                raw_swap = {"rain_24h_mm": "raw_rain_24h_mm", "rain_pct": "raw_rain_pct"}
                preds["A2"] = _ablate(
                    tr.assign(**{k: tr[v] for k, v in raw_swap.items()}),
                    va.assign(**{k: va[v] for k, v in raw_swap.items()}),
                    te.assign(**{k: te[v] for k, v in raw_swap.items()}),
                    feats_h,
                )
            if "snow_cover_pct" in d.columns:
                preds["A5"] = _ablate(tr, va, te, feats_h + ["snow_cover_pct"])
            if f"runoff_pct_no_camels_h{h}" in d.columns:
                nc = f"runoff_pct_no_camels_h{h}"
                preds["A6"] = _ablate(tr.assign(runoff_pct=tr[nc]), va.assign(runoff_pct=va[nc]), te.assign(runoff_pct=te[nc]), feats_h)
            test_pred = preds
    if mode == "full" and runoff_reference is None and "_runoff_h1" in df:   # table carrying Stage-1 simulated runoff
        from .stage2 import RunoffReference
        ref = df[df["date"].dt.year <= years[0][1]]
        runoff_reference = RunoffReference().fit({int(s): g["_runoff_h1"].dropna().to_numpy() for s, g in ref.groupby("subbasin_id")}).to_bundle()
    watch_warn = thr or {"watch": 0.25, "warning": 0.5}
    metrics = build_metrics(test_pred, thr=watch_warn["warning"], stage1=stage1_metrics, bias=bias_metrics,
                            model_version=model_version or "v1", n_boot=eval_boot)
    bundle = build_bundle(heads, watch_warn, runoff_reference if mode == "full" else None, bias_correction, mode, model_version)
    write_bundle(bundle, out_dir, metrics)
    test_pred.to_csv(out_dir / "test_predictions.csv", index=False)
    return {"bundle": bundle, "metrics": metrics, "predictions": test_pred}
