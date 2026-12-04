"""Caravan MultiMet — selective GCS zarr access for genuine IFS HRES forecasts and IMERG nowcast.

GCS bucket (public, anonymous):  gs://caravan-multimet/v1.1/{HRES,IMERG}/timeseries.zarr/
HRES temporal coverage:           2016-01-01 → 2024-09-30
HRES coordinate:                  date = forecast issue day, lead_time = [1 day, 2 days, …, 10 days]
Variables used:
  hres_total_precipitation   [mm day-1] at lead_time 1 and 2
  hres_temperature_2m        [°C]       at lead_time 0 (day-of issuance, used as "analysis")
  imerg_total_precipitation  [mm day-1] from IMERG product (nowcast, lead 0)

Himalayan basin shortlist: Indus window lat 29–36N / lon 70–82E, elevation ≥ 1500 m, capped to
MAX_BASINS.  Requires the core Caravan attributes file (from Zenodo 6578598 remotezip or any
Caravan attributes CSV on disk) to identify basins by gauge_id.

IMPORTANT: The HRES forecast for issue day d provides total_precipitation accumulated over the
24 h starting at the initialisation time (00 UTC) ending +24 h and +48 h respectively:
  precip_ifs_mm_lead1 = hres_total_precipitation.sel(lead_time=1 day) on issue date d
     → valid for calendar day d+1 (UTC)
  precip_ifs_mm_lead2 = hres_total_precipitation.sel(lead_time=2 days)
     → valid for calendar day d+2 (UTC)

For Stage-1 NeuralHydrology, the convention is:
  "precip_ifs_mm" in the NetCDF = the genuine forecast precipitation valid at that date.
  It is built by: row for date D receives hres_total_precipitation with issue_date = D−1,
  lead_time = 1 day (so the model sees tomorrow's IFS prediction, not today's observation).
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

GCS_ROOT = "gs://caravan-multimet/v1.1"
PRODUCTS = {"HRES": "hres_total_precipitation", "IMERG": "imerg_total_precipitation"}
TEMP_BAND = "hres_temperature_2m"
HRES_START = "2016-01-01"
HRES_END = "2024-09-30"
MAX_BASINS = 25


def _open_zarr(product: str):
    """Open the GCS zarr store anonymously."""
    import xarray as xr
    return xr.open_zarr(
        f"{GCS_ROOT}/{product}/timeseries.zarr/",
        chunks=None,
        storage_options={"token": "anon"},
    )


def himalayan_basin_ids(attrs_df: pd.DataFrame, max_basins: int = MAX_BASINS) -> list[str]:
    """Filter to Himalayan gauges: Indus/Beas window, elevation >= 1500 m, return gauge_id list."""
    df = attrs_df.copy()
    for col in ("gauge_lat", "lat"):
        if col in df.columns:
            df["_lat"] = pd.to_numeric(df[col], errors="coerce")
            break
    for col in ("gauge_lon", "lon"):
        if col in df.columns:
            df["_lon"] = pd.to_numeric(df[col], errors="coerce")
            break
    elev_col = next((c for c in df.columns if "elev" in c.lower()), None)
    if elev_col:
        df["_elev"] = pd.to_numeric(df[elev_col], errors="coerce")
    else:
        df["_elev"] = 0.0
    mask = (
        df.get("_lat", 0).between(29, 36) &
        df.get("_lon", 0).between(70, 82) &
        (df["_elev"] >= 1500)
    )
    sub = df[mask].sort_values("_elev", ascending=False).head(max_basins)
    return sub["gauge_id"].astype(str).tolist() if "gauge_id" in sub.columns else sub.index.astype(str).tolist()


def fetch_hres(basin_ids: list[str], out_dir: Path) -> pd.DataFrame:
    """Download IFS HRES lead-1/lead-2 precipitation and lead-0 temperature for selected basins.

    Returns a DataFrame with columns:
        basin_id, issue_date, precip_ifs_mm_lead1, precip_ifs_mm_lead2, tmean_ifs_c_lead0
    """
    import xarray as xr
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / "hres_raw.parquet"
    if cache.exists():
        return pd.read_parquet(cache)

    ds = _open_zarr("HRES")
    available_basins = [b for b in basin_ids if b in ds.basin.values]
    if not available_basins:
        return pd.DataFrame()

    sub = ds[[PRODUCTS["HRES"], TEMP_BAND]].sel(basin=available_basins).compute()
    precip = sub[PRODUCTS["HRES"]]  # dims: basin, date, lead_time
    temp = sub[TEMP_BAND]

    lead_times = precip.lead_time.values
    lead1 = lead_times[np.argmin(np.abs(pd.to_timedelta(lead_times).total_seconds() - 86400))]
    lead2 = lead_times[np.argmin(np.abs(pd.to_timedelta(lead_times).total_seconds() - 2 * 86400))]
    lead0 = lead_times[0]

    frames = []
    for b in available_basins:
        dates = pd.to_datetime(precip.date.values)
        p1 = precip.sel(basin=b, lead_time=lead1).values
        p2 = precip.sel(basin=b, lead_time=lead2).values
        t0 = temp.sel(basin=b, lead_time=lead0).values
        frames.append(pd.DataFrame({
            "basin_id": b,
            "issue_date": dates,
            "precip_ifs_mm_lead1": p1,
            "precip_ifs_mm_lead2": p2,
            "tmean_ifs_c_lead0": t0,
        }))

    result = pd.concat(frames, ignore_index=True)
    result.to_parquet(cache, index=False)
    return result


def ifs_for_stage1(hres_df: pd.DataFrame, basin_id: str) -> pd.DataFrame:
    """Return (date, precip_ifs_mm, tmean_ifs_c) with the IFS convention:
       row for valid_date D = IFS issued on D-1 at lead_time 1 day.
       date column is the valid_date (what the model predicts for).
    """
    df = hres_df[hres_df["basin_id"] == basin_id].copy()
    df["date"] = pd.to_datetime(df["issue_date"]) + pd.Timedelta(days=1)
    return df[["date", "precip_ifs_mm_lead1", "precip_ifs_mm_lead2", "tmean_ifs_c_lead0"]].rename(
        columns={
            "precip_ifs_mm_lead1": "precip_ifs_mm",
            "precip_ifs_mm_lead2": "precip_ifs_mm_h2",
            "tmean_ifs_c_lead0": "tmean_c",
        }
    ).sort_values("date").reset_index(drop=True)
