"""Caravan core (Zenodo 6578598, CC-BY-4.0) — selective remote-zip retrieval.

The full Caravan.zip is 4.28 GB; we never download it. The `remotezip` package reads the
zip central directory over HTTP range requests and extracts only:
  1. attribute CSVs  (needed to shortlist Himalayan gauges)
  2. time-series CSVs for the shortlisted gauges (real observed streamflow)
"""
from __future__ import annotations
import io
from pathlib import Path
import pandas as pd

CARAVAN_ZIP = "https://zenodo.org/api/records/6578598/files/Caravan.zip/content"


def _rz():
    from remotezip import RemoteZip
    return RemoteZip(CARAVAN_ZIP)


def read_attributes(rz) -> pd.DataFrame:
    """Concatenate every attributes_* CSV inside the archive (small, ~ a few MB)."""
    names = [n for n in rz.namelist() if "attributes" in n and n.endswith(".csv")]
    frames = []
    for n in names:
        try:
            frames.append(pd.read_csv(io.BytesIO(rz.read(n))))
        except Exception:
            continue
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def shortlist_basins(attrs: pd.DataFrame, lat=(29, 36), lon=(70, 82), min_elev=1500, max_basins=25) -> pd.DataFrame:
    """Himalayan gauges: Indus window, elevation, data availability via gauge attributes."""
    df = attrs.copy()
    df["gauge_id"] = df["gauge_id"].astype(str)

    lat_col = next((c for c in df.columns if "gauge_lat" in c.lower() or c == "latitude"), None)
    lon_col = next((c for c in df.columns if "gauge_lon" in c.lower() or c == "longitude"), None)
    elev_col = next((c for c in df.columns if "elev" in c.lower() or c.startswith("ele_mt")), None)
    if lat_col is None or lon_col is None:
        raise RuntimeError(f"Caravan attributes missing gauge coordinates. Columns: {list(df.columns)}")

    df["_lat"] = pd.to_numeric(df[lat_col], errors="coerce")
    df["_lon"] = pd.to_numeric(df[lon_col], errors="coerce")
    df["_elev"] = pd.to_numeric(df[elev_col], errors="coerce") if elev_col else 0.0
    sel = df[df["_lat"].between(*lat) & df["_lon"].between(*lon) & (df["_elev"] >= min_elev)]
    if len(sel) > max_basins:
        sel = sel.sort_values("_elev", ascending=False).head(max_basins)
    return sel


def fetch_timeseries(rz, gauge_ids: list[str], out_dir: Path) -> dict[str, pd.DataFrame]:
    """Read per-gauge time-series CSVs (observed streamflow, ERA5-Land forcing) from the remote zip."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / "caravan_timeseries.parquet"
    if cache.exists():
        cached = pd.read_parquet(cache)
        return {b: g.drop(columns=["basin_id"]) for b, g in cached.groupby("basin_id")}

    names = rz.namelist()
    result: dict[str, pd.DataFrame] = {}
    for gid in gauge_ids:
        match = [n for n in names if "/csv/" in n and n.endswith(".csv") and Path(n).stem == gid]
        if not match:
            match = [n for n in names if n.endswith(f"/{gid}.csv")]
        if not match:
            match = [n for n in names if "/csv/" in n and n.endswith(".csv") and Path(n).stem.startswith(gid)]
        if not match:
            continue
        try:
            df = pd.read_csv(io.BytesIO(rz.read(match[0])))
        except Exception:
            continue
        df["date"] = pd.to_datetime(df["date"])
        result[gid] = df.set_index("date").sort_index()

    if result:
        pd.concat(
            [g.assign(basin_id=gid).reset_index() for gid, g in result.items()],
            ignore_index=True,
        ).to_parquet(cache, index=False)
    return result


def streamflow_q(df: pd.DataFrame) -> pd.Series:
    """Daily mean streamflow [m3/s] from a Caravan time-series frame, clipped to physical values."""
    s = pd.to_numeric(df.get("streamflow"), errors="coerce")
    s = s.where(s >= 0)
    s.index = pd.to_datetime(s.index).normalize()
    return s.groupby(level=0).mean()
