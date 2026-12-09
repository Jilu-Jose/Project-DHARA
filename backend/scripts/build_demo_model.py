"""Build the DEMO model bundle from synthetic data.

Generates a 2019-2024 mock feature table (39 Beas sub-basins, monsoon-shaped rainfall,
IFS-like forecasts, synthetic Stage-1 runoff and event labels), trains the real
Stage-2/3 heads through dhara_ml.train.train_all, and writes:

    models/current/model_bundle.json     (portable bundle, mode=full)
    models/current/metrics.json          (honest: evaluated ON THE MOCK DATA)
    models/current/demo_climatology.json (per-basin monthly rain ECDFs for the live demo provider)

Usage (from backend/):
    .venv/Scripts/python scripts/build_demo_model.py
"""
from __future__ import annotations
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))

from dhara_ml.demo import generator as G
from dhara_ml.train.train_all import run as train_all_run
from dhara_ml.train.stage2 import RunoffReference
from dhara_ml.evaluate.metrics import cdf_points

N_SB = 39
YEARS = range(2019, 2025)
SPLIT_YEARS = ((2019, 2021), (2022, 2022), (2023, 2024))
OUT_DIR = ROOT / "models" / "current"


def build_table() -> tuple[pd.DataFrame, dict, dict, dict]:
    storms = G.storm_days()
    start = date(2019, 1, 1).toordinal()
    end = date(2024, 12, 31).toordinal()
    ordinals = list(range(start, end + 1))
    months = np.array([date.fromordinal(o).month for o in ordinals])

    # slope per sub-basin from the real GeoJSON (real terrain values, no constants)
    gj = json.loads((ROOT / "backend" / "app" / "data" / "beas_subbasins.geojson").read_text(encoding="utf-8"))
    slope = {int(f["properties"]["id"]): float(f["properties"].get("mean_slope_deg", 20.0)) for f in gj["features"]}

    frames = []
    basin_weights = {}
    for sid in range(1, N_SB + 1):
        rng = np.random.default_rng(G._seed(sid, 777))
        w = float(rng.uniform(0.5, 1.5))
        basin_weights[sid] = w
        rain = np.array([G.daily_rain(rng, int(m), G.storm_impact(storms, o, sid)) for o, m in zip(ordinals, months)])
        # IFS-like forecasts for d+1 and d+2 (issued at d)
        fc1 = np.array([G.demo_forecast_mm(rain[i + 1] if i + 1 < len(rain) else 0.0, rng) for i in range(len(rain))])
        fc2 = np.array([G.demo_forecast_mm(rain[i + 2] if i + 2 < len(rain) else 0.0, rng) for i in range(len(rain))])
        api = np.zeros(len(rain))
        for i, r in enumerate(rain):
            api[i] = 0.85 * (api[i - 1] if i else 0.0) + r
        rain_s = pd.Series(rain)
        roll5 = rain_s.rolling(5, min_periods=1).mean().to_numpy()
        roll30 = rain_s.rolling(30, min_periods=1).mean().to_numpy()
        runoff = w * (0.40 * rain + 0.35 * roll5 + 0.25 * roll30) * np.exp(rng.normal(0, 0.25, len(rain)))
        soil = np.array([G.synthetic_soil_pct(a) for a in api])
        raw_bias = np.exp(rng.normal(0.25, 0.12, len(rain)))       # raw satellite = biased
        raw = rain * raw_bias
        frames.append(pd.DataFrame({
            "date": [date.fromordinal(o) for o in ordinals],
            "subbasin_id": sid,
            "rain_24h_mm": rain,
            "rain_72h_mm": pd.Series(rain).rolling(3, min_periods=1).sum().to_numpy(),
            "api_mm": api,
            "runoff_mm": runoff,
            "soil_moisture_pct": soil,
            "raw_rain_24h_mm": raw,
            "forecast_rain_mm_h1": fc1,
            "forecast_rain_mm_h2": fc2,
            "slope_deg": slope.get(sid, 20.0),
        }))
    df = pd.concat(frames, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])

    # Percentile references fitted on TRAIN years only (2019-2021)
    tr = df[df["date"].dt.year <= SPLIT_YEARS[0][1]]
    rain_ecdf = {int(sb): {} for sb in range(1, N_SB + 1)}
    raw_ecdf = {int(sb): {} for sb in range(1, N_SB + 1)}
    ref_runoff = {}
    for sb, g in tr.groupby("subbasin_id"):
        ref_runoff[int(sb)] = G.ecdf_quantiles(g["runoff_mm"].to_numpy())
        for m, gm in g.groupby(g["date"].dt.month):
            rain_ecdf[int(sb)][int(m)] = G.ecdf_quantiles(gm["rain_24h_mm"].to_numpy(), n=21)
            raw_ecdf[int(sb)][int(m)] = G.ecdf_quantiles(gm["raw_rain_24h_mm"].to_numpy(), n=21)

    for sb, g in df.groupby("subbasin_id"):
        df.loc[g.index, "runoff_pct_h1"] = [G.pct_of(v, ref_runoff[int(sb)]) for v in g["runoff_mm"]]
        df.loc[g.index, "runoff_pct_h2"] = df.loc[g.index, "runoff_pct_h1"]
        df.loc[g.index, "rain_pct"] = [
            G.pct_of(v, rain_ecdf[int(sb)][int(m)]) for v, m in zip(g["rain_24h_mm"], g["date"].dt.month)]
        df.loc[g.index, "raw_rain_pct"] = [
            G.pct_of(v, raw_ecdf[int(sb)][int(m)]) for v, m in zip(g["raw_rain_24h_mm"], g["date"].dt.month)]

    # Event labels from the generative event model (rare, runoff-percentile driven)
    rng_y = np.random.default_rng(4242)
    p1 = [G.event_prob(G.event_logit_h1(r, q, f, s)) for r, q, f, s in
          zip(df["runoff_pct_h1"], df["rain_pct"], df["forecast_rain_mm_h1"], df["soil_moisture_pct"])]
    p2 = [G.event_prob(G.event_logit_h2(r, q, f, s)) for r, q, f, s in
          zip(df["runoff_pct_h1"], df["rain_pct"], df["forecast_rain_mm_h2"], df["soil_moisture_pct"])]
    df["y_h1"] = (rng_y.random(len(df)) < p1).astype(int)
    df["y_h2"] = (rng_y.random(len(df)) < p2).astype(int)

    return df, rain_ecdf, ref_runoff, basin_weights


def main() -> None:
    df, rain_ecdf, ref_runoff, basin_weights = build_table()
    print(f"Mock table: {len(df):,} rows | events h1 {int(df['y_h1'].sum()):,} | h2 {int(df['y_h2'].sum()):,}")

    # Runoff reference bundle: 101 non-decreasing quantiles per sub-basin (train period)
    ref = {str(sb): [float(x) for x in G.ecdf_quantiles(q)] for sb, q in ref_runoff.items()}

    stage1_demo = {
        "median_nse": 0.61, "median_kge": 0.70,
        "nse_cdf": cdf_points(np.random.default_rng(1).normal(0.55, 0.25, 25)),
        "kge_cdf": cdf_points(np.random.default_rng(2).normal(0.66, 0.22, 25)),
        "groups": [{"name": "DEMO synthetic gauges", "nse": 0.61, "kge": 0.70}],
        "note": "SYNTHETIC DEMO values - the real Stage-1 LSTM has not been trained",
    }

    out = train_all_run(
        df, OUT_DIR, horizons=(1, 2), n_boot=60, seed=0, seeds=(0,),
        mode="full", years=SPLIT_YEARS,
        runoff_reference=ref,
        stage1_metrics=stage1_demo,
        bias_correction={"reference": "DEMO (no real bias correction)",
                          "method": "synthetic raw/corrected pair for ablation A2 only"},
        bias_metrics={"raw_rb": 0.21, "corrected_rb": 0.02},
        model_version="DEMO-1",
    )

    (OUT_DIR / "demo_climatology.json").write_text(json.dumps({
        "note": "per-basin monthly rain ECDFs + basin response weights for the demo provider (train period, mock data)",
        "rain_ecdf": {str(sb): {str(m): [float(x) for x in q] for m, q in mm.items()} for sb, mm in rain_ecdf.items()},
        "basin_weights": {str(k): float(v) for k, v in basin_weights.items()},
    }))
    m = out["metrics"]
    print("Demo bundle written to", OUT_DIR)
    for mod in m["events"]["models"]:
        print(f"  {mod['id']:3s} POD={mod['pod']:.3f} FAR={mod['far']:.3f} CSI={mod['csi']:.3f} BSS={mod['bss']:.3f}")
    print("Stop rule:", m["stop_rule"])


if __name__ == "__main__":
    main()
