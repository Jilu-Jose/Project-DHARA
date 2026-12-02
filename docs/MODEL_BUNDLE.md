# DHARA model bundle (v1) — the contract between `ml/` (export) and `backend/` (inference)

The backend never imports torch/sklearn. `ml` exports a portable directory `models/current/`:

- `model_bundle.json` (below)
- `metrics.json` (see API_CONTRACT.md "Model performance"; served by `GET /api/model/metrics`)

```json
{
  "schema": 1,
  "name": "dhara-stage3",
  "version": "2026-12-01-a",
  "trained_at": "ISO",
  "mode": "full",                       // "full" (needs runoff_pct) or "rainfall_only"
  "thresholds": {"watch": 0.25, "warning": 0.50},
  "heads": {
    "1": {                               // horizon in days (1 = next day, 2 = day after)
      "features": ["runoff_pct", "rain_pct", "api_mm", "slope_deg"],
      "mean": [0.0, 0.0, 0.0, 0.0],      // standardisation fitted on TRAIN only
      "std":  [1.0, 1.0, 1.0, 1.0],
      "intercept": -3.2,
      "coef": [1.1, 0.8, 0.4, 0.2],      // logistic regression on standardised features
      "isotonic": {"x": [0.0, 0.1, 1.0], "y": [0.0, 0.05, 1.0]},   // np.interp(p_raw, x, y)
      "bootstrap": [{"intercept": -3.1, "coef": [1.0, 0.8, 0.5, 0.2]}]   // <=200 refits for the interval
    },
    "2": {"...": "same structure"}
  },
  "runoff_reference": {                  // per sub-basin simulated daily runoff quantiles (2001-2014)
    "1": [0.0, 0.2, 0.3]                 // q at probabilities linspace(0,1,101); used for Stage-2 percentiles
  },
  "bias_correction": {                   // optional: monthly quantile-mapping tables per sub-basin
    "1": {"7": {"sat": [0.0, 1.0], "ref": [0.0, 1.2]}}
  },
  "stage1": {"kind": "neuralhydrology", "run_dir": "runs/stage1_xxx", "n_samples": 100}   // optional, null if absent
}
```

Feature names the backend can supply per sub-basin per issue time (the only names allowed in `features`):
`runoff_pct` (mean Stage-2 percentile, 0-1), `rain_pct` (rainfall percentile vs sub-basin and month, 0-1),
`api_mm`, `rain_24h_mm`, `rain_72h_mm`, `forecast_rain_mm` (IFS rainfall for the target day), `soil_moisture_pct`, `slope_deg`.

Inference (backend, numpy only), per head:
`z = (x - mean) / std`; `p_raw = sigmoid(intercept + coef·z)`; `p = interp(p_raw, iso.x, iso.y)`;
interval = 2.5th/97.5th percentile of `p` over the bootstrap parameter sets.
Alert level: `0` if `p < watch`, `1` if `watch <= p < warning`, else `2`.
