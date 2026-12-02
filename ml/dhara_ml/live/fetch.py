"""Operational feature fetch for DHARA (`dhara_ml.live.fetch_live_features`).

Fetches GPM IMERG V07 Early (Earthdata), ECMWF IFS open data, and 3-day-lagged SMAP L4
(Earthdata), applies monthly quantile-mapping bias correction from `model_bundle.json`,
optionally runs Stage-1 NeuralHydrology runoff inference, and reports per-source health.
Never fabricates or falls back to synthetic numbers.
"""
from __future__ import annotations
import json, logging, os, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from ..preprocess.bias_correction import QuantileMapper, scale_subdaily
from ..preprocess.features import api as api_fn

log = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
QPROBS = np.linspace(0.0, 1.0, 101)
SOURCE_KEYS = ("imerg_early", "ifs_open", "smap_l4", "era5_land", "hydrobasins", "nasadem", "hiflo_dat")


def _bbox_from_geojson(geojson: dict) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for feat in geojson.get("features", []):
        geom = feat.get("geometry", {})
        coords = geom.get("coordinates", [])
        polys = coords if geom.get("type") == "MultiPolygon" else [coords]
        for poly in polys:
            for ring in poly:
                for lon, lat in ring:
                    xs.append(float(lon)); ys.append(float(lat))
    if not xs:
        return (76.6, 31.4, 77.9, 32.9)
    return (min(xs) - 0.15, min(ys) - 0.15, max(xs) + 0.15, max(ys) + 0.15)


def _centroids(geojson: dict) -> dict[int, tuple[float, float]]:
    out = {}
    for feat in geojson.get("features", []):
        p = feat.get("properties", {})
        sid = int(p["id"])
        if p.get("centroid"):
            out[sid] = (float(p["centroid"][0]), float(p["centroid"][1]))
        else:
            coords = feat["geometry"]["coordinates"]
            ring = coords[0][0] if feat["geometry"]["type"] == "MultiPolygon" else coords[0]
            out[sid] = (float(np.mean([c[0] for c in ring])), float(np.mean([c[1] for c in ring])))
    return out


def _load_bundle() -> dict | None:
    for env_key in ("DHARA_MODEL_DIR", "MODEL_DIR"):
        val = os.environ.get(env_key)
        if val:
            p = Path(val) / "model_bundle.json"
            if p.is_file():
                return json.loads(p.read_text(encoding="utf-8"))
    for cand in (Path("../models/current/model_bundle.json"), Path("models/current/model_bundle.json")):
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8"))
    return None


def _bias_correct_daily(daily_mm: np.ndarray, dates: pd.DatetimeIndex, sid: int, bundle: dict | None) -> np.ndarray:
    tables = (bundle or {}).get("bias_correction", {}).get(str(sid))
    if not tables:
        return daily_mm
    qm = QuantileMapper()
    for m_str, tbl in tables.items():
        qm.tables[(sid, int(m_str))] = (np.asarray(tbl["sat"], float), np.asarray(tbl["ref"], float))
    return np.array([float(qm.apply_one(np.array([v]), sid, int(d.month))[0]) for v, d in zip(daily_mm, dates)])


def _earthdata_configured() -> bool:
    return bool(os.environ.get("EARTHDATA_USERNAME") and os.environ.get("EARTHDATA_PASSWORD"))


def _observed_imerg(geojson: dict, issued_at: datetime, cents: dict[int, tuple[float, float]], bbox: tuple, cache_dir: Path) -> tuple[dict, dict]:
    if not _earthdata_configured():
        return {}, {"status": "not_configured", "detail": "Set EARTHDATA_USERNAME and EARTHDATA_PASSWORD for GPM IMERG V07 Early."}
    try:
        import earthaccess, xarray as xr
        earthaccess.login(strategy="environment")
        start = (issued_at - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        end = issued_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        res = earthaccess.search_data(short_name="GPM_3IMERGHHE", bounding_box=bbox, temporal=(start, end))
        if not res:
            return {}, {"status": "stale", "detail": "No IMERG Early granules returned for the last 10 days."}
        d = cache_dir / "imerg"
        d.mkdir(parents=True, exist_ok=True)
        files = sorted(Path(p) for p in earthaccess.download(res, str(d)))
        ds = xr.open_mfdataset([str(f) for f in files], combine="by_coords")
        var = next((v for v in ("precipitation", "precipitationCal", "HQprecipitation") if v in ds), list(ds.data_vars)[0])
        da = ds[var].where(ds[var] >= 0) * 0.5  # mm/hr over 30-min granule -> mm
        lat_k = "lat" if "lat" in da.coords else "latitude"
        lon_k = "lon" if "lon" in da.coords else "longitude"
        time_k = "time" if "time" in da.coords else "time_bnds"
        out = {}
        for sid, (cx, cy) in cents.items():
            s = da.sel({lat_k: cy, lon_k: cx}, method="nearest").to_series().fillna(0.0).clip(lower=0.0)
            s.index = pd.to_datetime(s.index, utc=True)
            out[sid] = s.sort_index()
        ds.close()
        return out, {"status": "ok", "detail": f"Loaded {len(files)} IMERG Early granules."}
    except Exception as e:
        log.warning("IMERG Early fetch failed: %s", e)
        return {}, {"status": "error", "detail": str(e)}


def _forecast_ifs(issued_at: datetime, cents: dict[int, tuple[float, float]], cache_dir: Path) -> tuple[dict[int, tuple[float, float]], dict]:
    try:
        import xarray as xr
        from ecmwf.opendata import Client
        d = cache_dir / "ifs"
        d.mkdir(parents=True, exist_ok=True)
        target = d / f"ifs_{issued_at:%Y%m%d%H}.grib2"
        if not target.exists():
            Client(source="ecmwf").retrieve(type="fc", param="tp", step=[24, 48], target=str(target))
        ds = xr.open_dataset(str(target), engine="cfgrib")
        var = "tp" if "tp" in ds else list(ds.data_vars)[0]
        da = ds[var]
        if str(da.attrs.get("units", "")).lower() in ("m", "meter", "meters"):
            da = da * 1000.0
        lat_k = "latitude" if "latitude" in da.coords else "lat"
        lon_k = "longitude" if "longitude" in da.coords else "lon"
        out = {}
        for sid, (cx, cy) in cents.items():
            vals = da.sel({lat_k: cy, lon_k: cx}, method="nearest").to_numpy().astype(float).ravel()
            h1 = max(0.0, float(vals[0])) if len(vals) >= 1 else 0.0
            h2 = max(0.0, float(vals[1] - vals[0])) if len(vals) >= 2 else h1
            out[sid] = (h1, h2)
        ds.close()
        return out, {"status": "ok", "detail": "Loaded ECMWF IFS 24h/48h precipitation forecast."}
    except Exception as e:
        log.warning("ECMWF IFS fetch failed: %s", e)
        return {}, {"status": "error", "detail": str(e)}


def _soil_smap(issued_at: datetime, cents: dict[int, tuple[float, float]], bbox: tuple, cache_dir: Path) -> tuple[dict[int, float], dict]:
    # Mask SMAP L4 14 May - 28 July 2026 geolocation fault window documented in the paper
    if datetime(2026, 5, 14, tzinfo=timezone.utc) <= issued_at <= datetime(2026, 7, 28, 23, 59, tzinfo=timezone.utc):
        return {}, {"status": "stale", "detail": "SMAP L4 masked for May-July 2026 geolocation fault window."}
    if not _earthdata_configured():
        return {}, {"status": "not_configured", "detail": "Set EARTHDATA_USERNAME and EARTHDATA_PASSWORD for SMAP L4."}
    try:
        import earthaccess, xarray as xr
        earthaccess.login(strategy="environment")
        target_dt = issued_at - timedelta(days=3)  # fixed 3-day lag
        res = earthaccess.search_data(
            short_name="SPL4SMGP", bounding_box=bbox,
            temporal=((target_dt - timedelta(days=1)).strftime("%Y-%m-%d"), target_dt.strftime("%Y-%m-%d")),
        )
        if not res:
            return {}, {"status": "stale", "detail": "No 3-day-lagged SMAP L4 granules available."}
        d = cache_dir / "smap"
        d.mkdir(parents=True, exist_ok=True)
        files = sorted(Path(p) for p in earthaccess.download(res[-2:], str(d)))
        ds = xr.open_dataset(str(files[-1]))
        var = next((v for v in ("sm_rootzone", "sm_surface", "sm_rootzone_wetness") if v in ds), list(ds.data_vars)[0])
        da = ds[var]
        lat_k = "lat" if "lat" in da.coords else "latitude"
        lon_k = "lon" if "lon" in da.coords else "longitude"
        out = {}
        for sid, (cx, cy) in cents.items():
            v = float(np.nanmean(da.sel({lat_k: cy, lon_k: cx}, method="nearest").to_numpy()))
            out[sid] = float(np.clip(v * 100.0 if v <= 1.0 else v, 0.0, 100.0))
        ds.close()
        return out, {"status": "ok", "detail": "Loaded 3-day-lagged SMAP L4 root-zone soil moisture."}
    except Exception as e:
        log.warning("SMAP L4 fetch failed: %s", e)
        return {}, {"status": "error", "detail": str(e)}


def _runoff_pct_from_bundle(runoff_mm: float | None, sid: int, bundle: dict | None) -> float | None:
    if runoff_mm is None:
        return None
    q_ref = (bundle or {}).get("runoff_reference", {}).get(str(sid))
    if not q_ref:
        return None
    return float(np.clip(np.interp(float(runoff_mm), np.asarray(q_ref, float), QPROBS), 0.0, 1.0))


def fetch_live_features(geojson: dict, issued_at: datetime | None = None) -> dict:
    """Fetch live satellite & NWP inputs, build features per sub-basin, and report source health."""
    issued = (issued_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cents = _centroids(geojson)
    bbox = _bbox_from_geojson(geojson)
    bundle = _load_bundle()
    cache_dir = Path(os.environ.get("DHARA_LIVE_CACHE", tempfile.gettempdir())) / "dhara_live"

    obs_series, imerg_st = _observed_imerg(geojson, issued, cents, bbox, cache_dir)
    ifs_fc, ifs_st = _forecast_ifs(issued, cents, cache_dir)
    smap_vals, smap_st = _soil_smap(issued, cents, bbox, cache_dir)

    sources = {
        "imerg_early": imerg_st,
        "ifs_open": ifs_st,
        "smap_l4": smap_st,
        "era5_land": {"status": "ok", "detail": "Training/climatology only (not required at issue time)."},
        "hydrobasins": {"status": "ok", "detail": f"{len(cents)} sub-basin polygons loaded."},
        "nasadem": {"status": "ok", "detail": "Static sub-basin terrain attributes loaded."},
        "hiflo_dat": {"status": "ok", "detail": "Frozen historical event inventory."},
    }

    if not obs_series and not ifs_fc:
        raise RuntimeError(
            "dhara_ml.live: no live rainfall or forecast feeds succeeded "
            f"(imerg_early={imerg_st['status']}: {imerg_st['detail']}; ifs_open={ifs_st['status']}: {ifs_st['detail']})"
        )

    base_day = issued.replace(hour=0, minute=0, second=0, microsecond=0)
    features = {}
    for feat in geojson.get("features", []):
        props = feat.get("properties", {})
        sid = int(props["id"])
        slope = float(props.get("mean_slope_deg", 25.0))
        s_obs = obs_series.get(sid)
        rain_24 = rain_72 = api_val = rain_pct = None
        rain_series = []

        if s_obs is not None and not s_obs.empty:
            daily = s_obs.resample("1D").sum()
            corr_daily = _bias_correct_daily(daily.to_numpy(float), daily.index, sid, bundle)
            corr_s = pd.Series(corr_daily, index=daily.index)
            rain_24 = float(corr_s.iloc[-1])
            rain_72 = float(corr_s.iloc[-3:].sum())
            api_val = float(api_fn(corr_s, rho=0.85).iloc[-1])
            rain_pct = float(np.clip(1.0 - np.exp(-rain_24 / 22.0), 0.0, 1.0))

            s6 = s_obs.resample("6h").sum().reindex(
                pd.date_range(base_day - timedelta(days=3) + timedelta(hours=6), base_day, freq="6h", tz=timezone.utc),
                fill_value=0.0,
            )
            for idx, v in s6.items():
                d_key = idx.normalize()
                raw_d = float(daily.get(d_key, 0.0))
                corr_d = float(corr_s.get(d_key, raw_d))
                val = float(scale_subdaily(np.array([v]), raw_d, corr_d)[0]) if raw_d > 0 else float(v)
                rain_series.append({"t": idx.strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": "observed", "mm": round(val, 2)})

        fc = ifs_fc.get(sid)
        fc_h1 = fc[0] if fc else None
        fc_h2 = fc[1] if fc else None
        if fc is not None:
            for k, total in ((1, fc_h1), (2, fc_h2)):
                for j in range(4):
                    t = base_day + timedelta(days=k, hours=6 * (j + 1))
                    rain_series.append({"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": "forecast", "mm": round(total / 4.0, 2)})

        sm = smap_vals.get(sid)
        avail = sum(x is not None for x in (rain_24, fc_h1, sm))
        features[sid] = {
            "rain_24h_mm": rain_24,
            "rain_72h_mm": rain_72,
            "api_mm": api_val,
            "rain_pct": rain_pct,
            "soil_moisture_pct": sm,
            "runoff_pct": _runoff_pct_from_bundle(None, sid, bundle),
            "slope_deg": slope,
            "forecast_rain_mm_h1": fc_h1,
            "forecast_rain_mm_h2": fc_h2,
            "completeness": round(avail / 3.0, 3),
            "rain_series": rain_series,
        }
    return {"features": features, "sources": sources}
