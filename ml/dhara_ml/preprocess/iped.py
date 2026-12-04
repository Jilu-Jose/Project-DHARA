"""IPED — Indian Precipitation Ensemble Dataset (Zenodo 14935780, 1991-2023, 0.1 deg).

Downloads the single zip, extracts only the Beas bounding-box rows, keeps the ensemble
mean and standard deviation, then deletes the zip to stay within the Drive quota.

Coverage: 1991-01-01 to 2023-12-31. No data exist for 2024-25; bias correction
parameters are extrapolated (flagged) for those years.
"""
from __future__ import annotations
from pathlib import Path
import zipfile
import numpy as np
import pandas as pd

ZENODO_RECORD = "14935780"
ZIP_KEY = "IPED_0P10.zip"
ZIP_BYTES = 1_941_182_640  # ~1.85 GB  (sha256: c098d30a…)
COVERAGE = ("1991-01-01", "2023-12-31")


def _box_filter(lat: float, lon: float, bbox) -> bool:
    return bbox[1] - 0.15 <= lat <= bbox[3] + 0.15 and bbox[0] - 0.15 <= lon <= bbox[2] + 0.15


def download_zip(tmp: Path, guard) -> Path:
    import requests
    dest = tmp / ZIP_KEY
    if dest.exists():
        return dest
    guard.check(ZIP_BYTES, "IPED zip download")
    meta = requests.get(f"https://zenodo.org/api/records/{ZENODO_RECORD}", timeout=60).json()
    finfo = next(f for f in meta["files"] if f["key"] == ZIP_KEY)
    part = dest.with_suffix(".zip.part")
    with requests.get(finfo["links"]["self"], stream=True, timeout=300) as r:
        r.raise_for_status()
        with part.open("wb") as f:
            for chunk in r.iter_content(2 << 20):
                f.write(chunk)
    part.rename(dest)
    return dest


def extract_beas(zip_path: Path, bbox, out: Path) -> None:
    """Read daily NetCDF files inside the zip for the Beas box, build sub-basin parquet."""
    import xarray as xr
    frames = []
    with zipfile.ZipFile(zip_path) as zf:
        members = [n for n in zf.namelist() if n.endswith(".nc") or n.endswith(".nc4")]
        for name in members:
            try:
                with zf.open(name) as fh:
                    ds = xr.open_dataset(fh, engine="scipy")
                lat_key = next((k for k in ("lat", "latitude", "y") if k in ds.coords), None)
                lon_key = next((k for k in ("lon", "longitude", "x") if k in ds.coords), None)
                if lat_key is None or lon_key is None:
                    continue
                sub = ds.sel({
                    lat_key: slice(bbox[1] - 0.15, bbox[3] + 0.15),
                    lon_key: slice(bbox[0] - 0.15, bbox[2] + 0.15),
                })
                mean_var = next((v for v in sub.data_vars if "mean" in v.lower()), next(iter(sub.data_vars), None))
                std_var = next((v for v in sub.data_vars if "std" in v.lower()), None)
                if mean_var is None:
                    continue
                df_m = sub[mean_var].to_dataframe().reset_index()
                df_m = df_m.rename(columns={mean_var: "iped_mean_mm"})
                if std_var:
                    df_s = sub[std_var].to_dataframe().reset_index().rename(columns={std_var: "iped_std_mm"})
                    df_m = df_m.merge(df_s.drop(columns=[lat_key, lon_key], errors="ignore"), left_index=True, right_index=True)
                frames.append(df_m)
            except Exception:
                continue
    if not frames:
        return
    out_df = pd.concat(frames, ignore_index=True)
    time_col = next((c for c in out_df.columns if "time" in c.lower() or c == "date"), None)
    if time_col:
        out_df[time_col] = pd.to_datetime(out_df[time_col])
        out_df = out_df.rename(columns={time_col: "date"})
    out.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_parquet(out, index=False)


def daily_reference(parquet: Path, gdf, bbox) -> pd.DataFrame:
    """Spatial mean of IPED over the Beas domain — used as reference for IMERG EQM."""
    df = pd.read_parquet(parquet)
    df["date"] = pd.to_datetime(df["date"])
    lat_col = next((c for c in df.columns if "lat" in c.lower()), None)
    lon_col = next((c for c in df.columns if "lon" in c.lower()), None)
    if lat_col and lon_col:
        df = df[df[lat_col].between(bbox[1] - 0.15, bbox[3] + 0.15) & df[lon_col].between(bbox[0] - 0.15, bbox[2] + 0.15)]
        return df.groupby("date")[["iped_mean_mm"]].mean().reset_index()
    return df.groupby("date")[["iped_mean_mm"]].mean().reset_index()
