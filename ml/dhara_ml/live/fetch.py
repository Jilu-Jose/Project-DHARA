"""Operational feature fetch, called by the backend LiveProvider as `dhara_ml.live.fetch_live_features(geojson, issued_at)`.

Not verified against live services from the build sandbox. Implement `_observed_rain` / `_forecast_rain` / `_soil` for your
chosen sources (IMERG Early via earthaccess, IFS via ecmwf-opendata, SMAP L4) using `dhara_ml.geo.zonal.zonal_mean`.
Until implemented this raises, so the backend reports status "error" instead of serving invented numbers.
"""
from __future__ import annotations


def fetch_live_features(geojson: dict, issued_at):
    raise NotImplementedError(
        "Live feeds are not implemented: write _observed_rain/_forecast_rain/_soil in dhara_ml/live/fetch.py "
        "returning {'features': {subbasin_id: {rain_24h_mm, rain_72h_mm, api_mm, rain_pct, soil_moisture_pct, runoff_pct, slope_deg, forecast_rain_mm_h1, forecast_rain_mm_h2, completeness, rain_series}}, 'sources': {key: {status, detail}}}; see ml/README.md"
    )
