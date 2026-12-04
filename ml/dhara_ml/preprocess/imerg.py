"""GPM IMERG V07 Early *daily* (GPM_3IMERGDE_07) for the Beas basin, per sub-basin, area-weighted.

Half-hourly Early (GPM_3IMERGHHE) is ~420k granules for 2001-2025 and is NOT used; the daily
Early product carries the same Early-run algorithm output aggregated to 24 h (GES DISC).
Each granule is read server-side via OPeNDAP so only the Beas box is transferred.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd


def to_dap(https_link: str) -> str:
    return https_link.replace("/data/GPM_L3", "/opendap/GPM_L3")


def pixel_weights(gdf_subbasins, lats: np.ndarray, lons: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fractional overlap of each sub-basin polygon with the 0.1-degree IMERG grid.

    Returns (w, lat_idx, lon_idx) where w[i] is the weight vector of sub-basin i over
    the flattened box (lat_idx x lon_idx pixels), rows sum to 1 (or 0 if no overlap).
    """
    import rasterio.features as rf
    from affine import Affine
    dlat, dlon = float(lats[1] - lats[0]), float(lons[1] - lons[0])
    box_lat = np.arange(lats.min() - dlat / 2, lats.max() + dlat / 2 + 1e-9, abs(dlat))
    box_lon = np.arange(lons.min() - dlon / 2, lons.max() + dlon / 2 + 1e-9, abs(dlon))
    nlat, nlon = len(box_lat) - 1, len(box_lon) - 1
    transform = Affine(dlon if dlon > 0 else -dlon, 0, box_lon[0], 0, -abs(dlat), box_lat[-1])
    w = np.zeros((len(gdf_subbasins), nlat * nlon))
    for i, geom in enumerate(gdf_subbasins.geometry):
        m = rf.rasterize([(geom, 1.0)], out_shape=(nlat, nlon), transform=transform, fill=0.0, all_touched=False)
        a = m.ravel()
        s = a.sum()
        w[i] = a / s if s > 0 else 0.0
    return w, box_lat[:-1] + abs(dlat) / 2, box_lon[:-1] + (abs(dlon)) / 2


def _search(year: int, bbox):
    import earthaccess
    return earthaccess.search_data(short_name="GPM_3IMERGDE", bounding_box=bbox, temporal=(f"{year}-01-01", f"{year}-12-31"))


def beas_year(year: int, bbox, gdf, session, tmp: Path, var_hint=("precipitation", "precipitationCal")) -> pd.DataFrame:
    """One year of area-weighted daily IMERG Early per sub-basin (server-side OPeNDAP subset)."""
    import xarray as xr
    ids = gdf["id"].astype(int).tolist()
    rows = {sid: {} for sid in ids}
    granules = _search(year, bbox)
    if not granules:
        return pd.DataFrame()
    w = None
    for g in granules:
        links = [l for l in g.data_links() if l.endswith(".nc4")]
        if not links:
            continue
        date = pd.to_datetime(str(g["native-id"]).split(".")[4][:8])
        try:
            ds = xr.open_dataset(to_dap(links[0]), engine="pydap", session=session)
            v = next((k for k in var_hint if k in ds.data_vars), next(iter(ds.data_vars)))
            la, lo = ("lat" if "lat" in ds.coords else "latitude"), ("lon" if "lon" in ds.coords else "longitude")
            box = ds[v].sel({la: slice(bbox[1] - 0.25, bbox[3] + 0.25), lo: slice(bbox[0] - 0.25, bbox[2] + 0.25)}).sortby(la).sortby(lo)
            sub = box.values.astype(float)
            if w is None:
                w, _, _ = pixel_weights(gdf, box[la].values, box[lo].values)
                w = w.reshape(len(gdf), *sub.shape)
            valid = np.isfinite(sub) & (sub >= 0)
            denom = (w * valid).sum(axis=(1, 2))
            num = (w * np.where(valid, sub, 0.0)).sum(axis=(1, 2))
            for i, sid in enumerate(ids):
                rows[sid][date] = float(num[i] / denom[i]) if denom[i] > 0 else np.nan
            ds.close()
        except Exception:
            continue
    frames = [pd.DataFrame({"date": list(r), "subbasin_id": sid, "imerg_early_mm": list(r.values())}) for sid, r in rows.items()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
