# DHARA ML — datasets, training, evaluation, export

Python ≥ 3.10. `pip install -e ".[all]"` (full) or `pip install -e .` (Stage 2/3 + evaluation only; CPU, seconds).

## Pipeline
| Step | Command / module | Output |
|---|---|---|
| 1. See / download datasets | `dhara-ml download --list` · `dhara-ml download imerg era5_land hydrobasins …` | `data/raw/<key>/`, `MANIFEST.json` (sha256) |
| 2. Sub-basins | `dhara_ml.geo.basin.clip_basin()` (HydroBASINS → Beas above Pandoh GeoJSON) | `beas_subbasins.geojson` |
| 3. Preprocess | `dhara_ml.preprocess.*` (zonal mean, quantile-mapping bias correction, half-hourly scaling, 24/72 h totals, API, percentiles, labels, kappa) | feature table |
| 4. Stage 1 LSTM | `dhara-ml stage1 --run` (NeuralHydrology `handoff_forecast_lstm` + CMAL) | `runs/…` |
| 5. Stage 2/3 + baselines + ablations | `dhara-ml train --features data/processed/features.parquet` | `models/current/` |
| 6. Use in the app | copy/mount `models/current` to the backend `MODEL_DIR` | `/api/model/metrics` fills the Model Performance page |

## Feature-table schema (step 5)
One row per sub-basin × issue day: `date, subbasin_id, rain_24h_mm, rain_72h_mm, api_mm, rain_pct, slope_deg, soil_moisture_pct`
and per horizon h∈{1,2}: `forecast_rain_mm_h{h}, runoff_pct_h{h}, y_h{h}`. Splits: Stage-3 train 2001–2014, validate/calibrate 2015–2018, test 2019–2025.
If the table also has `_runoff_h1` (simulated runoff) the Stage-2 reference ECDF is built from it; otherwise pass `runoff_reference` from your Stage-1 simulations (`RunoffReference.to_bundle()`).

## Honest status
- Tested here: all numeric code (CMAL, quantile mapping, scaling, API, ECDF, labels/kappa, Stage 3, metrics, stop rule, bundle ↔ numpy inference) — `pytest -q`.
- NOT tested here (no internet/GPU/data in the build sandbox): download adapters and every URL/collection id in `configs/data_sources.yaml` (`verified: false`, `TODO_CONFIRM`), the NeuralHydrology YAML keys, `geo/*` (needs geopandas/exactextract), `live/fetch.py` (a stub that raises on purpose).
- Ablation A5 (no bias correction) needs a feature table built from raw satellite rainfall and is not run automatically.
- The stop rule is evaluated automatically: if A0 does not beat B1 and B2 in CSI and BSS with non-overlapping block-bootstrap intervals, `metrics.json` says so and the UI shows it.
