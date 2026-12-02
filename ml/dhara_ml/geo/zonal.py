"""Area-weighted zonal means (paper Eq. 3). exactextract computes the exact fractional cell coverage."""
from __future__ import annotations
import numpy as np


def zonal_mean(raster_path: str, polygons_gdf, id_col: str = "id") -> dict[int, float]:
    from exactextract import exact_extract
    res = exact_extract(raster_path, polygons_gdf, ["mean"], include_cols=[id_col], output="pandas")
    return dict(zip(res[id_col], res["mean"]))


def slope_deg(dem: np.ndarray, cell_m: float) -> np.ndarray:
    gy, gx = np.gradient(dem.astype(float), cell_m)
    return np.degrees(np.arctan(np.hypot(gx, gy)))
