"""GPM IMERG V07 Early *daily* (GPM_3IMERGDE_07) for the Beas basin, per sub-basin, area-weighted.

Half-hourly Early (GPM_3IMERGHHE) is ~420k granules for 2001-2025 and is NOT used; the daily
Early product carries the same Early-run algorithm output aggregated to 24 h (GES DISC).
Each granule is read server-side via OPeNDAP so only the Beas box is transferred.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd


def to_dap(https_link: str, proto: str = "dap4") -> str:
    dap_http = https_link.replace("/data/GPM_L3", "/opendap/GPM_L3")
    return f"{proto}://{dap_http.split('://', 1)[-1]}" if proto else dap_http


def pixel_weights(gdf_subbasins, lats: np.ndarray, lons: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fractional overlap of each sub-basin polygon with the 0.1-degree IMERG grid.

    Assumes `lats` is descending (north -> south) and `lons` is ascending (west -> east), matching north-up Affine.
    """
    import rasterio.features as rf
    from affine import Affine
    nlat, nlon = len(lats), len(lons)
    dlat = abs(float(lats[1] - lats[0])) if nlat > 1 else 0.1
    dlon = abs(float(lons[1] - lons[0])) if nlon > 1 else 0.1
    west = float(lons.min()) - dlon / 2.0
    north = float(lats.max()) + dlat / 2.0
    transform = Affine(dlon, 0.0, west, 0.0, -dlat, north)
    w = np.zeros((len(gdf_subbasins), nlat * nlon))
    for i, geom in enumerate(gdf_subbasins.geometry):
        m = rf.rasterize([(geom, 1.0)], out_shape=(nlat, nlon), transform=transform, fill=0.0, all_touched=True)
        a = m.ravel()
        s = a.sum()
        w[i] = a / s if s > 0 else 0.0
    return w, np.linspace(float(lats.max()), float(lats.min()), nlat), np.linspace(float(lons.min()), float(lons.max()), nlon)


def _search(year: int, bbox):
    import earthaccess
    return earthaccess.search_data(short_name="GPM_3IMERGDE", bounding_box=bbox, temporal=(f"{year}-01-01", f"{year}-12-31"))


def _granule_date(g, link: str) -> pd.Timestamp:
    import re
    nid = str(g.get("meta", {}).get("native-id") or g.get("native-id", "") or link)
    m = re.search(r"\.(\d{8})(?:-|\.)", nid)
    if not m:
        raise ValueError(f"Cannot parse date from IMERG granule {nid!r}")
    return pd.to_datetime(m.group(1), format="%Y%m%d")


def _open_granule_box(link: str, bbox, session, tmp: Path, var_hint=("precipitation", "precipitationCal")):
    """Try server-side OPeNDAP subset (DAP4 -> DAP2) first; fall back to streaming the single ~5 MB .nc4 to tmp."""
    import xarray as xr
    last_err = None
    for opener in ("dap4", "dap2", "https"):
        tmp_nc = None
        try:
            if opener in ("dap4", "dap2"):
                ds = xr.open_dataset(to_dap(link, opener), engine="pydap", session=session)
            else:
                tmp_nc = tmp / Path(link).name
                if not tmp_nc.exists():
                    with session.get(link, stream=True, timeout=60) as r:
                        if r.status_code == 403:
                            raise PermissionError(
                                "403 Forbidden from NASA GES DISC. Approve 'NASA GESDISC DATA ARCHIVE' at "
                                "https://urs.earthdata.nasa.gov/approved_apps and re-run."
                            )
                        r.raise_for_status()
                        with tmp_nc.open("wb") as f:
                            for ch in r.iter_content(1 << 20):
                                f.write(ch)
                ds = xr.open_dataset(tmp_nc)
            v = next((k for k in var_hint if k in ds.data_vars), next(iter(ds.data_vars)))
            la = "lat" if "lat" in ds.coords else "latitude"
            lo = "lon" if "lon" in ds.coords else "longitude"
            da = ds[v].isel(time=0) if "time" in ds[v].dims else ds[v].squeeze(drop=True)
            box = da.sel({la: slice(bbox[1] - 0.25, bbox[3] + 0.25), lo: slice(bbox[0] - 0.25, bbox[2] + 0.25)})
            if box.sizes.get(la, 0) == 0:
                box = da.sel({la: slice(bbox[3] + 0.25, bbox[1] - 0.25), lo: slice(bbox[0] - 0.25, bbox[2] + 0.25)})
            box = box.sortby(la, ascending=False).sortby(lo, ascending=True).transpose(la, lo)
            vals = box.values.astype(float)
            lats, lons = box[la].values, box[lo].values
            ds.close()
            return vals, lats, lons
        except PermissionError:
            raise
        except Exception as e:
            last_err = e
        finally:
            if tmp_nc is not None and tmp_nc.exists():
                tmp_nc.unlink(missing_ok=True)
    raise RuntimeError(f"IMERG open failed for {link}: {last_err}")


def beas_year(year: int, bbox, gdf, session, tmp: Path, var_hint=("precipitation", "precipitationCal"), max_workers: int = 6) -> pd.DataFrame:
    """One year of area-weighted daily IMERG Early per sub-basin (OPeNDAP + HTTPS fallback)."""
    from concurrent.futures import ThreadPoolExecutor
    import threading
    ids = gdf["id"].astype(int).tolist()
    rows = {sid: {} for sid in ids}
    granules = _search(year, bbox)
    if not granules:
        return pd.DataFrame()

    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    tls = threading.local()
    lock = threading.Lock()
    state = {"w": None, "first_err": None}

    def _sess():
        if not hasattr(tls, "s"):
            import earthaccess
            tls.s = earthaccess.get_requests_https_session() if session is None else session
        return tls.s

    def _one(g):
        links = [l for l in g.data_links() if l.endswith(".nc4")]
        if not links:
            return None
        try:
            date = _granule_date(g, links[0])
            sub, lats, lons = _open_granule_box(links[0], bbox, _sess(), tmp, var_hint=var_hint)
            with lock:
                if state["w"] is None:
                    w2, _, _ = pixel_weights(gdf, lats, lons)
                    state["w"] = w2.reshape(len(gdf), *sub.shape)
                w = state["w"]
            valid = np.isfinite(sub) & (sub >= 0)
            denom = (w * valid).sum(axis=(1, 2))
            num = (w * np.where(valid, sub, 0.0)).sum(axis=(1, 2))
            return date, [float(num[i] / denom[i]) if denom[i] > 0 else np.nan for i in range(len(ids))]
        except Exception as e:
            with lock:
                if state["first_err"] is None:
                    state["first_err"] = repr(e)
            return None

    if max_workers <= 1:
        results = [_one(g) for g in granules]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            results = list(ex.map(_one, granules))
    for item in results:
        if item is None:
            continue
        date, vals = item
        for sid, val in zip(ids, vals):
            rows[sid][date] = val
    if not any(rows.values()) and state["first_err"]:
        raise RuntimeError(f"All IMERG {year} granules failed; first error: {state['first_err']}")
    frames = [pd.DataFrame({"date": list(r), "subbasin_id": sid, "imerg_early_mm": list(r.values())}) for sid, r in rows.items() if r]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
