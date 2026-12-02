# DHARA API contract (v1)

Base URL: `/api`. JSON everywhere. Times are ISO-8601 UTC strings (`2026-07-14T08:30:00Z`); the UI converts to IST.
Auth: `Authorization: Bearer <jwt>`. Roles: `viewer` < `official` < `admin`.
Public (no auth): everything under `/api/system/*`, `/api/subbasins`, `/api/forecasts/*`, `/api/model/metrics`, `/api/health`.
Auth required: `/api/alerts*` and `/api/audit*` (role `official` or `admin`), `/api/pipeline/run` (`admin`).

Alert levels: `0 = normal`, `1 = watch`, `2 = warning`. `level_name` is `"normal" | "watch" | "warning"`.
Forecast `mode`: `"full"` (hindcast-forecast LSTM + event head, run A0), `"rainfall_only"` (logistic on rainfall features, baseline B2), `"rule"` (IMD rainfall-category rule, baseline B1 = the flagged fallback).
Colors (theme): normal green `#1E6B3A`/tint `#E3F1E6`; watch orange `#F57C20`/tint `#FDE8D3`; warning deep orange `#D84315`; page white.

## System
`GET /api/health` -> `{"status":"ok"}`

`GET /api/system/status`
```json
{
  "version": "1.0.0",
  "demo_mode": true,
  "now": "2026-07-14T08:30:00Z",
  "basin": {"name": "Beas basin upstream of Pandoh Dam", "area_km2": 5278, "n_subbasins": 14},
  "model": {"name": "dhara-stage3", "version": "demo-0", "mode": "rule", "trained_at": null},
  "last_run": {"issued_at": "...", "status": "ok", "completeness": 0.98, "duration_s": 1.2} ,
  "counts": {"normal": 10, "watch": 3, "warning": 1},
  "thresholds": {"watch": 0.25, "warning": 0.5},
  "horizon_labels": {"1": "Tomorrow", "2": "Day after"}
}
```
`last_run` may be `null` before the first run. `demo_mode=true` means data is synthetic: the UI MUST show a persistent "DEMO DATA" banner.

`GET /api/system/data-sources` -> list of
`{"key":"imerg_early","name":"GPM IMERG V07 Early","kind":"observed_rain","latency":"~4 h","last_success":"ISO|null","status":"ok|stale|error|demo|not_configured","detail":"string"}`
Keys: `imerg_early`, `ifs_open`, `smap_l4`, `era5_land`, `hydrobasins`, `nasadem`, `hiflo_dat`.

## Sub-basins
`GET /api/subbasins` -> GeoJSON `FeatureCollection`; each feature `properties`:
`{"id": 1, "name": "Upper Parbati", "name_hi": "ऊपरी पार्वती", "tributary": "Parbati", "district": "Kullu", "area_km2": 142.3, "elev_min_m": 1340, "elev_max_m": 4800, "mean_slope_deg": 32.1, "centroid": [77.35, 32.0], "is_demo_geometry": true}`
Geometry: Polygon/MultiPolygon in EPSG:4326.

## Forecasts
`GET /api/forecasts/latest?horizon=1` (horizon 1|2, default 1)
```json
{"issued_at":"ISO","horizon":1,"valid_date":"2026-07-15","mode":"rule","completeness":0.98,
 "items":[{"subbasin_id":1,"name":"Upper Parbati","probability":0.44,"ci_low":0.38,"ci_high":0.51,
   "level":1,"level_name":"watch","mode":"rule","completeness":1.0,
   "drivers":{"rain_24h_mm":78.4,"rain_72h_mm":120.0,"forecast_rain_mm":64.0,"soil_moisture_pct":86.0,"api_mm":95.0,"runoff_percentile":null}}]}
```
`runoff_percentile` is `null` unless mode is `full`. In `rule` mode `ci_low`/`ci_high` are `null` and `probability` is a NOMINAL score from the IMD rainfall categories (not a calibrated probability): the UI must say so.

`GET /api/forecasts/subbasin/{id}`
```json
{"subbasin": {<feature properties>},
 "latest": {"h1": <item>, "h2": <item>},
 "rainfall_series": [{"t":"ISO","kind":"observed|forecast","mm":12.3}],
 "trend": [{"date":"2026-07-11","kind":"past|forecast","p":0.2,"lo":0.1,"hi":0.3}],
 "soil": {"current_pct": 84, "dry_pct": 32, "trigger_pct": 75},
 "runoff": {"percentile": 94, "watch_pct": 75, "severe_pct": 90} ,
 "assets": [{"id":1,"name":"...","kind":"bridge|settlement|hydropower|road|other","lat":31.9,"lon":77.1,"note":"..."}]}
```
`runoff` is `null` unless mode is `full`. `rainfall_series` is 6-hourly: 4 observed days then 2 forecast days. `trend` is up to 3 past days then 2 forecast days (valid dates of the h=1 and h=2 forecasts); `lo`/`hi` may be `null`.

`GET /api/forecasts/history?subbasin_id=1&days=30` -> `[{"issued_at":"ISO","horizon":1,"probability":0.2,"level":0}]`

## Auth
`POST /api/auth/login` (form fields `username`, `password`) -> `{"access_token":"...","token_type":"bearer","user":{"id":1,"email":"official@dhara.local","full_name":"District Official","role":"official"}}`
`GET /api/auth/me` -> user object. 401 on bad/missing token, 403 on insufficient role.

## Alerts (role official|admin)
Alert object:
```json
{"id":7,"subbasin_id":1,"subbasin_name":"Upper Parbati","level":2,"level_name":"warning","probability":0.68,
 "ci_low":0.61,"ci_high":0.74,"horizon":1,"status":"draft|approved|rejected|dispatched",
 "valid_from":"ISO","valid_to":"ISO","message_en":"...","message_hi":"...","channels":["email","webhook"],
 "model_version":"demo-0","mode":"rule","completeness":0.99,"created_at":"ISO",
 "decided_by":"Name|null","decided_at":"ISO|null","reject_reason":"string|null","dispatch_results":[{"channel":"email","ok":true,"detail":"..."}]}
```
`GET /api/alerts?status=draft` | `GET /api/alerts/{id}` |
`PATCH /api/alerts/{id}` body `{"message_en"?, "message_hi"?, "channels"?}` (draft only) |
`POST /api/alerts/{id}/approve` | `POST /api/alerts/{id}/reject` body `{"reason":"..."}` |
`POST /api/alerts/{id}/dispatch` body `{"channels":["email"]}` (approved only) |
`GET /api/alerts/{id}/cap` -> `application/xml` (CAP 1.2).
`GET /api/alerts/summary` -> `{"pending":2,"dispatched_today":1,"approved_not_dispatched":0}`
Channels available: `GET /api/alerts/channels` -> `[{"key":"email","label":"Email","configured":true},{"key":"webhook",...},{"key":"sms",...,"configured":false},{"key":"log",...}]`

## Audit (role official|admin)
`GET /api/audit?limit=100` -> `[{"id":1,"ts":"ISO","actor":"name","action":"alert.approve","entity":"alert","entity_id":"7","detail":{...},"hash":"hex","prev_hash":"hex"}]` (newest first)
`GET /api/audit/verify` -> `{"valid":true,"checked":42,"first_bad_id":null}`

## Model performance
`GET /api/model/metrics` -> `{"available":false}` until `metrics.json` is exported by `ml`, then the file content:
```json
{"available":true,"generated_at":"ISO","model_version":"v1","test_period":"2019-2025",
 "stage1":{"median_nse":null,"median_kge":null,"nse_cdf":[{"x":0.1,"y":0.05}],"kge_cdf":[],"groups":[{"name":"Caravan held-out","nse":0.6,"kge":0.55}]},
 "events":{"models":[{"id":"A0","name":"DHARA (A0)","pod":0.8,"far":0.3,"csi":0.58,"bss":0.2,"ci":{"csi":[0.4,0.7]}}],
           "reliability":{"A0":[{"p_mean":0.1,"obs_freq":0.08,"n":120}]},
           "pr":{"A0":[{"recall":0.0,"precision":1.0}]}},
 "ablation":[{"run":"A1","name":"No IFS forecast","csi":0.4,"bss":0.1,"dcsi":-0.18}],
 "subsets":[{"name":"All test years","pod":0.8,"far":0.3,"csi":0.58}],
 "bias_correction":{"raw_rb":0.35,"corrected_rb":0.02},
 "stop_rule":{"passed":true,"detail":"..."}}
```
Any numeric field may be `null`; the UI must render empty states, never crash.

## Pipeline
`POST /api/pipeline/run` (admin) -> `{"status":"ok","issued_at":"ISO","n_forecasts":28,"n_alert_drafts":2}`
