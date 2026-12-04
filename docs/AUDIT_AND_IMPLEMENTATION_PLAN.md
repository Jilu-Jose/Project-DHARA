# Project DHARA — Phase 1 Audit & Implementation Plan

Date: 2026-12-03. Audited: `ml/notebooks/train_stage1_colab.ipynb` (7 cells), `ml/dhara_ml/**`, `ml/configs/data_sources.yaml`, `ml/events/`, backend app, plus live verification of Zenodo records 14935780 (IPED), 6578598 (Caravan), the Caravan MultiMet paper (arXiv:2411.09459), NASA GES DISC IMERG V07 catalogue, and ECMWF Open Data.

---

## 1. CRITICAL FINDINGS (must fix)

| # | Finding | Evidence | Severity |
|---|---|---|---|
| F1 | **Fabricated IFS forecast rainfall.** `precip_ifs_mm` is assigned the *observed* precipitation series verbatim for CAMELS-IND and Caravan basins; for Beas it is `observed_rain.shift(-1)` / `shift(-2)`. | Notebook cell 3(b) `forecast_rain_mm_h1: s_rain.shift(-1)`; cell 3(d) `'precip_ifs_mm': pr_c`; cell 4 `'precip_ifs_mm': pr_s`. Cell 4 (Earthdata branch) re-derives `forecast_rain_mm_h1` from *corrected observed* IMERG `sr.shift(-1)`. | **Fatal** — future observations used as inputs; `precip_ifs_mm` has no forecast provenance anywhere. |
| F2 | **Label leakage via F1.** `y_h1` = event on day d+1 while `forecast_rain_mm_h1` = observed rainfall on day d+1. | Cells 3(b), 4, 6. | **Fatal** — Stage 3 event metrics are invalid as a forecast experiment. |
| F3 | **Synthetic soil moisture.** `soil_moisture_pct = clip(20 + 0.6·API)` when SMAP absent; also `smap_raw_pct` (volumetric m³/m³) multiplied by 100 with no unit basis. | Cell 6; `lag_smap` use. | High — fabricated observation. |
| F4 | **Arbitrary static constants.** `mean_slope_deg = 25.0` for every sub-basin; elevation fallback 2500 m; area fallback 300–500 km²; Caravan `slp_dg_sav/10` heuristic; cosine-synthesised temperature `12 − lapse − 9·cos(doy)`. | Cell 3(a), cell 4 (attr fallbacks), cell 4 Open-Meteo/cosine fallback. | High. |
| F5 | **Wrong temporal splits.** Notebook `SPLITS='2001-2019,2020-2022,2023-2024'` vs report 2001-2014 / 2015-2018 / 2019-2025. All leakage-sensitive fittings (percentiles, EQM, runoff reference, `train_end_year`) key off this wrong boundary. | Cell 2; cell 4 `train_end_y`; cell 6 `ref_mask = year <= 2019`. | High. |
| F6 | **Basin-level validation leakage.** `basins_val.txt` = first 80% of *training* basins (validation on seen basins); random basin split not tied to the temporal protocol. | Cell 4 end. | Medium. |
| F7 | **Test-time alignment tuning.** `best_shift` auto-detect (0/−1/−2) chosen by *maximising correlation with `forecast_rain_mm_h1`* — which is the leaked observed rainfall — over all years incl. test. | Cell 6. | High. |
| F8 | **IMD substituted for IMERG as the observed rainfall** (default path), with IMERG optional and then *bias-corrected toward IMD*. IPED is never used (yaml `TODO_CONFIRM`). | Cell 3(b), cell 4; `data_sources.yaml`. | High — methodology says IMERG observed, IPED reference. |
| F9 | **Half-hourly IMERG retrieval is infeasible & non-area-weighted.** `GPM_3IMERGHHE` (≈48 granules/day, global, 24 yr ≈ 420k granules) downloaded wholesale per year; aggregation by nearest centroid pixel, not area-weighted zonal mean. | Cell 3(e). | High. |
| F10 | **Caravan basin selection is not Himalayan.** Any global basin with `ele_mt_sav ≥ 1500` (includes Alps, Andes, Rockies); no spatial/monsoon relevance filter; `Caravan.zip` 4.28 GB re-downloaded to temp each run (deleted but time-costly); attributes joined by guesswork. | Cell 3(d). | Medium. |
| F11 | **No genuine IFS data path at all.** `fetch_ecmwf` retrieves only the *current* forecast; yaml openly states reanalysis proxies stand in for forecasts. | `download/cli.py`; `data_sources.yaml` (`ecmwf_ifs` note). | **Fatal** for the full forecast experiment unless Caravan MultiMet is wired in. |
| F12 | **Beas sub-basins carry NaN streamflow** into Stage-1 NetCDFs and are evaluated (NSE undefined); used only as prediction targets — acceptable, but the notebook prints metrics plumbing implying evaluation. | Cell 4, 6. | Low (documentation). |
| F13 | **Events**: only HiFlo-DAT + hand-compiled news; IFI-Impacts and INDOFLOODS absent; identical coordinates reused for many district-level records; duplicate-day events retained; no cross-inventory dedup, no disagreement analysis, no kappa. | `ml/events/hiflo_dat.csv`. | Medium. |
| F14 | **Non-resumable Earthdata loop** (all rows accumulate in RAM, saved once at the end); no disk-space checks before downloads; no manifests; CAMELS zip + extracted copy both kept on Drive (duplication). | Cells 3(c),(e). | Medium. |
| F15 | **Open-Meteo single point used as "ERA5"** for Beas temperature with an ad-hoc lapse-rate adjustment; ERA5-Land (CDS) never used. | Cell 4. | Medium. |
| F16 | HydroATLAS 56 static attributes **never integrated** (only area/slope/elev with fallbacks). | `data_sources.yaml` `TODO_CONFIRM`. | High for methodology parity. |

**What is sound and will be preserved:** the three-stage architecture itself (`handoff_forecast_lstm` + CMAL in `train/stage1.py`, `RunoffReference` in `stage2.py`, calibrated logistic + B0–B3/A0–A6 harness in `train_all.py`/`stage3.py`), the EQM implementation (`QuantileMapper`), API/percentile/label math (`features.py`, `labels.py`), metrics/stop-rule/bundle export, and the backend's use of the bundle.

---

## 2. VERIFIED DATASET FACTS

| Dataset | Verified source & coverage | Retrieval method (low-storage) | Est. download | Persistent cost |
|---|---|---|---|---|
| IMERG V07 Early **daily** | GES DISC `GPM_3IMERGDE_07`, daily 0.1°, 2000-06→present. (Half-hourly `GPM_3IMERGHHE` ≈ 420k granules — rejected.) | Harmony-py / GES DISC subsetting, bbox Beas, chunked ≤ 1 year per request (link-list cap 1,999 files), zonal area-weighted mean per sub-basin | ~50 KB × ~9,000 granules ≈ 0.5 GB transient, daily means kept only | < 50 MB parquet |
| IPED | Zenodo 14935780 (v5), 0.1°, 1991–2023, mean + std of 30 members, single `IPED_0P10.zip` 1.94 GB, CC-BY-4.0 | Single zip to `/content`, extract Beas box only, delete zip | 1.94 GB temp | < 20 MB parquet. **No 2024–25 coverage — documented gap.** |
| Caravan core | Zenodo 6578598 v0.3, `Caravan.zip` 4.28 GB, CC-BY-4.0 | **Range-request zip streaming** (`remotezip`): read central directory, fetch only the ~25 selected Himalayan (Indus/Beas-adjacent) basins' CSVs + attributes | ~200 MB effective | per-basin CSVs ≈ 150 MB |
| Caravan **MultiMet** | arXiv:2411.09459; Zenodo 14161235 (+ part 2) **and a GCP public bucket**; provides IMERG v07 Early nowcast, **IFS HRES forecasts**, GraphCast, CHIRPS-GEFS, alongside ERA5-Land, per Caravan basin | GCP bucket `gs://` listing → download only selected basins' IFS forecast + IMERG nowcast files | ~1–2 GB for 25 basins | < 300 MB netcdf |
| ECMWF Open Data | Real-time IFS/AIFS subset only; **no 2001–2024 historical archive** | Operational live fetch only (already stubbed in `live/fetch.py`) | — | — |
| SMAP L4 v8 | NSIDC SPL4SMGP, 2015-03-31→present, 3-hourly 9 km | earthaccess, Beas bbox, 3-day lag, overlap-period experiment only | ~5 GB transient, year-chunked, deleted after aggregation | < 10 MB parquet |
| ERA5-Land | CDS, 1950→present | cdsapi, area = Beas box, daily total precip + 2m temp, per-year | ~150 MB | < 10 MB parquet |
| CAMELS-IND | Zenodo 14999580 (178 MB "Sufficient") | Whole zip (already implemented; keep, verify coverage at runtime) | 178 MB | 178 MB raw + small processed (delete raw after verify? keep — it's the streamflow source) |
| HydroBASINS L12 Asia | hybas_as_lev12_v1c.zip | Already implemented (clip above Pandoh) | ~300 MB temp | < 5 MB GeoJSON |
| HydroATLAS | BasinATLAS L12 attribute CSVs (hydrosheds) | Download regional Asia CSV, join on `HYBAS_ID` | ~1 GB temp | < 5 MB parquet (56 attrs) |
| NASADEM | NASADEM_HGT via earthaccess | Beas tiles only (already implemented) | ~100 MB | < 1 MB (zonal stats) |
| Events | HiFlo-DAT (have), IFI-Impacts Zenodo 16994648, INDOFLOODS (BAMS-D-24-0008.1 SI), team SDMA/IMD | Manual/curated CSV merge with dedup + provenance | small | < 1 MB |
| MODIS MOD10A1 | LPDAAC | **Deferred** (optional ablation) | — | — |

**Total persistent target: < 1 GB in Drive (limit 10 GB), transient ≤ 6 GB in `/content/`.**

---

## 3. PROPOSED ARCHITECTURE (what changes)

### 3.1 New module `dhara_ml/preprocess/` additions
- `resumable.py` — `StorageGuard` (free-space check before every download, fails < 5 GB headroom), `DownloadManifest` (sha256, sizes, coverage), per-step `checkpoint.json` enabling restart, `step()` context manager that only deletes temp input after the output parquet passes validation.
- `imerg.py` — Harmony/GES DISC subsetting client for `GPM_3IMERGDE_07`; year-chunked; area-weighted zonal mean per sub-basin (rasterize sub-basin weights once on the 0.1° grid, not centroid nearest).
- `iped.py` — one-shot zip → Beas box → `iped_daily.parquet` (mean, std), then zip deleted.
- `caravan.py` — `remotezip` selective extraction (core) + GCS listing (MultiMet); basin shortlist = Indus ecoregion filter (lat 29–36, lon 70–82) ∩ elevation ≥ 1500 m ∩ monsoon relevance, capped 25.
- `ifs_forecast.py` — reads **only** MultiMet `ifs_*` forecast bands (precip, 2m temp) with init-time/valid-time/lead-time preserved; produces `precip_ifs_mm` (lead +1, +2 days) for the 25 gauged basins. **For Beas ungauged sub-basins `precip_ifs_mm` stays unavailable** → Beas stage-1 inference uses the hindcast mode only, and the full-forecast experiment for Beas is explicitly stopped/marked, per the non-negotiable rules.
- `smap.py`, `era5land.py`, `events_merge.py` (dedup by (date, ±25 km, source), district-level flagging, cross-inventory disagreement matrix, kappa only if two independent coders exist).

### 3.2 Notebook `train_stage1_colab.ipynb` (rewritten cells)
- **Cell 3** split into staged cells 3a–3i, each one resumable dataset step above.
- Delete: `shift(-1)`/`shift(-2)` forecast construction; `precip_ifs_mm = pr`; `20+0.6·API` soil moisture; `slope 25.0`; cosine temperature; Open-Meteo-as-ERA5.
- Stage-1 per-basin NetCDF schema becomes: `precip_imerg_mm` (observed IMERG V07 Early daily, EQM-corrected vs IPED), `precip_ifs_mm` + `tmean_ifs_c` (MultiMet genuine forecasts, gauged basins only), `tmean_c` (ERA5-Land observed), `streamflow` (CAMELS-IND/Caravan observed; NaN for Beas).
- **Splits corrected to 2001-2014 / 2015-2018 / 2019-2025** everywhere, with per-dataset real-coverage clamp (e.g. CAMELS-IND ends 2020 → its test is 2019-2020 and that is logged in the manifest; IPED ends 2023; SMAP starts 2015-03). `train_end_year = 2014` for every fitted statistic (EQM, percentiles, runoff reference, standardizer).
- Validation basins: held-out gauged basins (disjoint from train), not a subset of training basins.
- `best_shift` auto-alignment removed; NeuralHydrology date semantics validated once against a synthetic series instead.
- Bias correction: EQM fitted IMERG → IPED (month × sub-basin, train period only), parameters saved to `metadata/eqm_params.json`; IMD kept only as a clearly labelled cross-check.
- Stage 3 features: `runoff_pct`, `rain_pct`, `api_mm`, `slope_deg` (NASADEM/HydroATLAS real values), `soil_moisture_pct` (SMAP 2015+ overlap experiment only, never imputed), `forecast_rain_mm` (genuine IFS, gauged basins only).

### 3.3 Config / yaml
- `data_sources.yaml`: replace every `TODO_CONFIRM` with the verified records above (`caravan_multimet` record 14161235 + GCP bucket), `imerg` → `GPM_3IMERGDE` (daily Early, V07) with Harmony subset adapter, `iped` → zenodo 14935780, `hyd_atlas` → BasinATLAS L12 CSV URL, `verified: true` only for URLs actually exercised in a smoke test.

### 3.4 Ablation mapping (preserved)
A0 full · A1 no-IFS · A2 raw IMERG (no EQM) · A3 no-SMAP/API · A4 no-Stage-1 (=B2) · A5 +MODIS (deferred) · A6 no-CAMELS-IND.

### 3.5 Scientific limitations to be stated in every report
1. Genuine IFS forecasts exist only for the 25 gauged MultiMet basins and only within MultiMet's coverage; the Beas ungauged sub-basin full-forecast experiment is **stopped** and replaced by a labelled hindcast baseline (`train_rainfall_only_colab.ipynb` line, upgraded).
2. IPED ends 2023; EQM for 2024–25 extrapolates fitted parameters (flagged).
3. SMAP contributes only from 2015-04; API is the continuous wetness feature (as required).
4. Stage-1 NSE/KGE are computable only on gauged basins with real streamflow (CAMELS-IND/Caravan); Beas sub-basins are inference-only.
5. Test period 2019–2025 truncated to 2019–2020 for CAMELS-IND streamflow; documented, not silently changed.

---

## 4. EXACT CODE CHANGES (file-by-file)

| File | Change |
|---|---|
| `ml/dhara_ml/preprocess/resumable.py` | NEW: StorageGuard, DownloadManifest, step checkpoints, safe-cleanup |
| `ml/dhara_ml/preprocess/imerg.py` | NEW: Harmony daily-Early subsetter + area-weighted zonal aggregation |
| `ml/dhara_ml/preprocess/iped.py` | NEW: Beas extraction, EQM reference table |
| `ml/dhara_ml/preprocess/caravan.py` | NEW: remotezip selective core + GCS MultiMet basin fetch |
| `ml/dhara_ml/preprocess/ifs_forecast.py` | NEW: genuine IFS lead-time features (init/valid/lead preserved) |
| `ml/dhara_ml/preprocess/smap.py` `era5land.py` `events_merge.py` | NEW |
| `ml/dhara_ml/preprocess/bias_correction.py` | Keep; add `fit_from_iped()` (reference = IPED mean, sub-basin × month, train-period mask enforced by caller) |
| `ml/dhara_ml/preprocess/features.py` | Keep API/percentile; remove any centroid-only aggregation helper use in notebook; add `zonal_weights()` |
| `ml/dhara_ml/train/stage1.py` | basin files from held-out split; `precip_ifs_mm` optional per basin; seeds param |
| `ml/dhara_ml/train/train_all.py` | Splits default already 2001-2014/2015-2018/2019-2025 ✓; add coverage clamping + "forecast unavailable" mode flag |
| `ml/dhara_ml/download/cli.py` | Add adapters: `harmony`, `gcs`, `remotezip`; disk checks; drop `fetch_ecmwf` historical pretence (live only) |
| `ml/configs/data_sources.yaml` | Verified records as §3.3 |
| `ml/notebooks/train_stage1_colab.ipynb` | Rewritten per §3.2 |
| `ml/notebooks/train_rainfall_only_colab.ipynb` | Relabel explicitly as the no-IFS baseline |
| `docs/DATASET_PROVENANCE.md`, `docs/STORAGE_REPORT.md`, `docs/PREPROCESS_VALIDATION.md` | NEW deliverables |

---

## 5. STORAGE BUDGET (persistent, Drive, target < 1 GB)

| Item | Size |
|---|---|
| CAMELS-IND zip (kept: streamflow source) | 178 MB |
| Caravan 25-basin CSVs + attrs | ~150 MB |
| MultiMet 25-basin IFS/IMERG netCDF | ~300 MB |
| All processed parquet (IMERG, IPED, SMAP, ERA5L, HydroATLAS, features) | < 100 MB |
| Model checkpoints (3 seeds × best-epoch only + last) | ~150 MB |
| **Total** | **< 1 GB** (limit 10 GB; ≥ 5 GB headroom rule enforced by StorageGuard) |

Transient `/content/` peak: Caravan range-streaming avoids the 4.28 GB zip entirely; IPED zip 1.94 GB; SMAP year-chunks ≤ 5 GB; IMERG subsets ≤ 0.5 GB.

## 6. MISSING DEPENDENCIES

`harmony-py`, `remotezip`, `gcsfs`, `cdsapi` (+ CDS API key), `earthaccess` (already), `exactextract`, `neuralhydrology` (already). NASA Earthdata account (user must supply credentials); CDS API key (user must supply).

## 7. DECISIONS REQUIRED BEFORE PHASE 2

1. **Confirm the stopped-Beas-forecast position**: no genuine historical IFS exists for the Beas sub-basins themselves; the full forecast experiment runs on the 25 MultiMet gauged Himalayan basins, and Beas gets the labelled hindcast baseline. (This follows your non-negotiable rules; confirm.)
2. Provide Earthdata + CDS credentials when running on Colab.
3. Approve the 25-basin MultiMet shortlist criteria (Indus window, elev ≥ 1500 m, IFS coverage complete).
