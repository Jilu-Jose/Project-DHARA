"""Event labels (paper Eq. 1) and inter-coder agreement (Eq. 2)."""
from __future__ import annotations
import numpy as np
import pandas as pd


def daily_labels(events: pd.DataFrame, subbasin_ids, dates, sb_col="subbasin_id", date_col="date") -> pd.DataFrame:
    """y[s,d] = 1 if any event record is geocoded to sub-basin s on day d. Returns the full grid (s x d), 0 for no record."""
    grid = pd.MultiIndex.from_product([sorted(subbasin_ids), pd.to_datetime(dates)], names=[sb_col, date_col]).to_frame(index=False)
    ev = events[[sb_col, date_col]].copy()
    ev[date_col] = pd.to_datetime(ev[date_col]).dt.normalize()
    ev["y"] = 1
    ev = ev.drop_duplicates([sb_col, date_col])
    out = grid.merge(ev, on=[sb_col, date_col], how="left")
    out["y"] = out["y"].fillna(0).astype(int)
    return out


def assign_to_subbasins(events: pd.DataFrame, gdf_subbasins, lon="lon", lat="lat", id_col="id") -> pd.DataFrame:
    """Spatial join of event points to sub-basin polygons (needs geopandas). Unplaceable records are dropped and counted."""
    import geopandas as gpd  # lazy
    pts = gpd.GeoDataFrame(events.copy(), geometry=gpd.points_from_xy(events[lon], events[lat]), crs="EPSG:4326")
    j = gpd.sjoin(pts, gdf_subbasins[[id_col, "geometry"]].to_crs("EPSG:4326"), how="left", predicate="within")
    j = j.rename(columns={id_col: "subbasin_id"})
    return pd.DataFrame(j.drop(columns=["geometry", "index_right"], errors="ignore"))


def shift_label(df: pd.DataFrame, h: int, sb="subbasin_id", date="date", y="y") -> pd.Series:
    """Label for day d+h aligned to issue day d."""
    key = df[[sb, date, y]].copy()
    key[date] = pd.to_datetime(key[date]) - pd.Timedelta(days=h)
    m = df[[sb, date]].merge(key, on=[sb, date], how="left")
    return m[y].to_numpy()


def cohens_kappa(a, b) -> float:
    """kappa = (p_o - p_e) / (1 - p_e) for two binary coders."""
    a, b = np.asarray(a).astype(int), np.asarray(b).astype(int)
    po = float((a == b).mean())
    pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return 1.0 if pe == 1.0 else (po - pe) / (1 - pe)
