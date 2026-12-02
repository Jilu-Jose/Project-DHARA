"""Clip HydroBASINS level-12 polygons to the Beas basin above Pandoh Dam and export the GeoJSON used by the backend."""
from __future__ import annotations
import json
from pathlib import Path

PANDOH = (77.0614, 31.6697)   # approximate dam location (lon, lat): CONFIRM with your own survey data


def upstream_ids(gdf, outlet_id):
    """Walk the HydroBASINS NEXT_DOWN graph upstream from the outlet sub-basin."""
    seen, stack = set(), [outlet_id]
    by_next = gdf.groupby("NEXT_DOWN")["HYBAS_ID"].apply(list).to_dict()
    while stack:
        i = stack.pop()
        if i in seen:
            continue
        seen.add(i)
        stack.extend(by_next.get(i, []))
    return seen


def clip_basin(shp: Path, out_geojson: Path, outlet=PANDOH):
    import geopandas as gpd
    from shapely.geometry import Point
    g = gpd.read_file(shp).to_crs("EPSG:4326")
    hit = g[g.contains(Point(*outlet))]
    if hit.empty:
        raise RuntimeError("outlet point is not inside any HydroBASINS polygon; adjust PANDOH")
    ids = upstream_ids(g, int(hit.iloc[0]["HYBAS_ID"]))
    b = g[g["HYBAS_ID"].isin(ids)].copy()
    b["id"] = range(1, len(b) + 1)
    b["area_km2"] = b.to_crs("EPSG:6933").area / 1e6
    out_geojson.parent.mkdir(parents=True, exist_ok=True)
    b[["id", "HYBAS_ID", "area_km2", "geometry"]].to_file(out_geojson, driver="GeoJSON")
    return b
