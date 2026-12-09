import json
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..config import Settings, get_settings
from ..db import get_db
from ..models import Forecast, PipelineRun, SubBasin, utcnow
from ..pipeline import get_bundle, thresholds
from ..providers import SOURCE_KEYS
from .forecasts import iso

router = APIRouter(tags=["system"])

SOURCES = {
    "imerg_early": ("GPM IMERG V07 Early", "observed_rain", "~4 h"),
    "ifs_open": ("ECMWF IFS open data", "forecast_rain", "hours after model run"),
    "smap_l4": ("SMAP L4 root-zone soil moisture", "soil_moisture", "~2.5 d (lagged 3 d)"),
    "era5_land": ("ERA5-Land (training / climatology)", "reanalysis", "~5 d (training only)"),
    "hydrobasins": ("HydroBASINS / HydroATLAS level 12", "static", "static"),
    "nasadem": ("NASADEM terrain", "static", "static"),
    "hiflo_dat": ("HiFlo-DAT + flood inventories (labels)", "labels", "static (frozen label file)"),
}


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/system/status")
def status(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    b = get_bundle(s)
    w, wn = thresholds(s, b)
    run = db.execute(select(PipelineRun).where(PipelineRun.status == "ok").order_by(PipelineRun.issued_at.desc()).limit(1)).scalar_one_or_none()
    issued = db.scalar(select(func.max(Forecast.issued_at)).where(Forecast.horizon == 1))
    counts = {"normal": 0, "watch": 0, "warning": 0}
    if issued:
        for lvl, n in db.execute(select(Forecast.level, func.count()).where(Forecast.horizon == 1, Forecast.issued_at == issued).group_by(Forecast.level)):
            counts[("normal", "watch", "warning")[lvl]] = n
    n_sb = db.scalar(select(func.count()).select_from(SubBasin))
    area = 0.0
    for r in db.execute(select(SubBasin)).scalars():
        area += float(r.props.get("area_km2") or 0)
    return {"version": s.app_version, "demo_mode": s.demo_mode, "now": iso(utcnow()),
            "basin": {"name": "Beas basin upstream of Pandoh Dam", "area_km2": round(area) if area else 5278, "n_subbasins": n_sb},
            "model": {"name": b.name if b else "rule-b1", "version": b.version if b else "none", "mode": b.mode if b else "rule", "trained_at": b.trained_at if b else None},
            "last_run": None if not run else {"issued_at": iso(run.issued_at), "status": run.status, "completeness": round(run.completeness, 3), "duration_s": round(run.duration_s, 2)},
            "counts": counts, "thresholds": {"watch": w, "warning": wn}, "horizon_labels": {"1": "Tomorrow", "2": "Day after"}}


@router.get("/system/data-sources")
def data_sources(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    run = db.execute(select(PipelineRun).order_by(PipelineRun.issued_at.desc()).limit(1)).scalar_one_or_none()
    last_ok = db.execute(select(PipelineRun).where(PipelineRun.status == "ok").order_by(PipelineRun.issued_at.desc()).limit(1)).scalar_one_or_none()
    out = []
    for key in SOURCE_KEYS:
        name, kind, latency = SOURCES[key]
        st = (run.sources or {}).get(key) if run else None
        status_ = (st or {}).get("status") or "not_configured"
        out.append({"key": key, "name": name, "kind": kind, "latency": latency, "last_success": iso(last_ok.issued_at) if last_ok and status_ == "ok" else None,
                    "status": status_, "detail": (st or {}).get("detail") or "no successful run yet"})
    return out


@router.get("/model/metrics")
def model_metrics(s: Settings = Depends(get_settings)):
    f = s.model_path / "metrics.json"
    if not f.exists():
        return {"available": False}
    try:
        d = json.loads(f.read_text())
    except ValueError:
        return {"available": False}
    d["available"] = True
    return d
