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
    """Read daily/annual NetCDF files inside the zip for the Beas box, build Beas parquet.

    Handles 1D (lat, lon) and 2D (y, x) coordinate variables, separate Mean/SD files, and .nc/.nc4/.nc.gz.
    """
    import gzip, shutil
    import xarray as xr
    mean_frames, std_frames = [], []
    first_err = None
    sample_schema = None
    tmp_nc = zip_path.parent / "_iped_member.nc"
    with zipfile.ZipFile(zip_path) as zf:
        all_names = zf.namelist()
        members = [n for n in all_names if n.endswith((".nc", ".nc4", ".nc.gz"))]
        for name in members:
            try:
                with zf.open(name) as src, tmp_nc.open("wb") as dst:
                    if name.endswith(".gz"):
                        with gzip.GzipFile(fileobj=src) as gz:
                            shutil.copyfileobj(gz, dst)
                    else:
                        shutil.copyfileobj(src, dst)
                with xr.open_dataset(tmp_nc) as ds:
                    if sample_schema is None:
                        sample_schema = (name, dict(ds.sizes), list(ds.coords), list(ds.data_vars))
                    all_v = {**ds.coords, **ds.data_vars}
                    lat_name = next((k for k in all_v if k.lower() in ("lat", "latitude", "nav_lat")), None)
                    lon_name = next((k for k in all_v if k.lower() in ("lon", "longitude", "nav_lon")), None)
                    if lat_name is None or lon_name is None:
                        continue
                    lat_v, lon_v = all_v[lat_name], all_v[lon_name]
                    # Choose numeric gridded rainfall variable (skip bounds / crs / scalar meta)
                    cand_vars = [
                        v for v in ds.data_vars
                        if ds[v].ndim >= 2 and not any(x in v.lower() for x in ("bnds", "bounds", "crs", "mapping"))
                        and v.lower() not in ("lat", "lon", "latitude", "longitude")
                    ]
                    if not cand_vars:
                        continue
                    box_mask = (
                        (lat_v >= bbox[1] - 0.15) & (lat_v <= bbox[3] + 0.15)
                        & (lon_v >= bbox[0] - 0.15) & (lon_v <= bbox[2] + 0.15)
                    )
                    need_vars = list(dict.fromkeys(cand_vars + [v for v in (lat_name, lon_name) if v in ds.data_vars]))
                    sub = ds[need_vars].where(box_mask, drop=True)
                    mean_var = next((v for v in cand_vars if any(t in v.lower() for t in ("mean", "pcp", "precip", "rain"))), None)
                    std_var = next((v for v in cand_vars if "std" in v.lower() or "sd" in v.lower()), None)
                    is_std_file = ("std" in name.lower() or "deviation" in name.lower()) and mean_var is None
                    if is_std_file:
                        std_var = std_var or cand_vars[0]
                    elif mean_var is None:
                        mean_var = cand_vars[0]

                    df = sub.to_dataframe().reset_index()
                    tcol = next((c for c in df.columns if "time" in c.lower() or c == "date"), None)
                    if tcol:
                        df["date"] = pd.to_datetime(df[tcol]).dt.normalize()
                    if lat_name not in df.columns:
                        continue
                    df = df.dropna(subset=[mean_var] if mean_var else [std_var])
                    if df.empty:
                        continue
                    if mean_var:
                        keep = df[["date", lat_name, lon_name, mean_var]].rename(
                            columns={lat_name: "lat", lon_name: "lon", mean_var: "iped_mean_mm"}
                        )
                        if std_var and std_var in df.columns and std_var != mean_var:
                            keep["iped_std_mm"] = df[std_var].to_numpy()
                        mean_frames.append(keep)
                    elif std_var:
                        keep = df[["date", lat_name, lon_name, std_var]].rename(
                            columns={lat_name: "lat", lon_name: "lon", std_var: "iped_std_mm"}
                        )
                        std_frames.append(keep)
            except Exception as e:
                if first_err is None:
                    first_err = f"{name}: {e!r}"
                continue
            finally:
                tmp_nc.unlink(missing_ok=True)
    if not mean_frames:
        raise RuntimeError(
            f"IPED extraction produced 0 valid rows from {zip_path} "
            f"(members[:5]={all_names[:5]}, sample={sample_schema}, first_err={first_err})"
        )
    out_df = pd.concat(mean_frames, ignore_index=True)
    if std_frames and "iped_std_mm" not in out_df.columns:
        std_df = pd.concat(std_frames, ignore_index=True)
        out_df = out_df.merge(std_df, on=["date", "lat", "lon"], how="left")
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
