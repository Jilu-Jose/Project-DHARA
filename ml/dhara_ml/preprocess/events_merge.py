"""Multi-inventory flood event merging, deduplication, district-level flagging, kappa.

Inventories:
  A. HiFlo-DAT  — already in ml/events/hiflo_dat.csv (geocoded, source=hiflo_dat)
  B. IFI-Impacts (Zenodo 16994648) — if available, expected as ifi_impacts.csv
  C. INDOFLOODS  — if available, expected as indofloods.csv
  D. Team-compiled SDMA/IMD — expected as sdma_imd.csv

Schema for every input CSV:
  date (YYYY-MM-DD), lat (float, optional), lon (float, optional),
  source (str), district (str, optional)

Output: events_merged.csv with columns:
  date, lat, lon, source, district, is_district_level, duplicate_flag
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

SPATIAL_TOL_KM = 25.0  # within 25 km + same day → duplicate candidate
TEMPORAL_TOL_DAYS = 0  # same calendar day required


def _haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    r = 6371.0
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = np.sin(dlat / 2) ** 2 + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def _load(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    for c in ("lat", "lon"):
        if c not in df.columns:
            df[c] = np.nan
    if "source" not in df.columns:
        df["source"] = path.stem
    if "district" not in df.columns:
        df["district"] = ""
    return df


def merge(events_dir: Path, out: Path) -> pd.DataFrame:
    """Read all available CSVs, stack, deduplicate, flag district-level records."""
    events_dir = Path(events_dir)
    out = Path(out)

    frames = []
    for name in ("hiflo_dat.csv", "ifi_impacts.csv", "indofloods.csv", "sdma_imd.csv"):
        f = _load(events_dir / name)
        if f is not None:
            frames.append(f)

    if not frames:
        raise RuntimeError(f"No event CSVs found in {events_dir}")

    df = pd.concat(frames, ignore_index=True).reset_index(drop=True)
    df["is_district_level"] = (df["lat"].isna() | df["lon"].isna()) | df.get("district", "").astype(str).ne("")
    df["duplicate_flag"] = False

    # Pairwise deduplication for geocoded records
    geo = df[~df["is_district_level"]].copy()
    geo = geo.reset_index(drop=False).rename(columns={"index": "_orig_idx"})
    for i in range(len(geo)):
        if geo.at[i, "duplicate_flag"]:
            continue
        for j in range(i + 1, len(geo)):
            if geo.at[j, "duplicate_flag"]:
                continue
            dt = abs((geo.at[i, "date"] - geo.at[j, "date"]).days)
            if dt > TEMPORAL_TOL_DAYS:
                continue
            dist = _haversine_km(
                geo.at[i, "lat"], geo.at[i, "lon"],
                geo.at[j, "lat"], geo.at[j, "lon"],
            )
            if dist <= SPATIAL_TOL_KM and geo.at[i, "source"] != geo.at[j, "source"]:
                df.loc[geo.at[j, "_orig_idx"], "duplicate_flag"] = True

    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def cohens_kappa_binary(labels_a: pd.Series, labels_b: pd.Series) -> dict:
    """Compute kappa for two independent binary coders on the same (date, subbasin_id) index.

    Returns kappa and agreement stats only if both series share >= 30 paired observations.
    """
    idx = labels_a.index.intersection(labels_b.index)
    if len(idx) < 30:
        return {"kappa": None, "n": len(idx), "note": "insufficient paired observations"}
    a, b = labels_a.reindex(idx).astype(int), labels_b.reindex(idx).astype(int)
    po = float((a == b).mean())
    pa, pb = float(a.mean()), float(b.mean())
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (po - pe) / (1 - pe) if pe < 1.0 else 1.0
    return {"kappa": round(kappa, 4), "po": round(po, 4), "pe": round(pe, 4), "n": len(idx)}
