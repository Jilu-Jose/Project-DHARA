from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..config import Settings, get_settings
from ..db import get_db
from ..models import Asset, FeatureSnapshot, Forecast, SubBasin, utcnow
from ..levels import NAMES

router = APIRouter(tags=["forecasts"])


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def item(f: Forecast, name: str) -> dict:
    return {"subbasin_id": f.subbasin_id, "name": name, "probability": round(f.probability, 4),
            "ci_low": None if f.ci_low is None else round(f.ci_low, 4), "ci_high": None if f.ci_high is None else round(f.ci_high, 4),
            "level": f.level, "level_name": NAMES[f.level], "mode": f.mode, "completeness": f.completeness, "drivers": f.drivers}


@router.get("/subbasins")
def subbasins(db: Session = Depends(get_db)):
    rows = db.execute(select(SubBasin).order_by(SubBasin.id)).scalars().all()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": r.id, "geometry": r.geometry, "properties": r.props} for r in rows]}


@router.get("/forecasts/latest")
def latest(horizon: int = Query(1, ge=1, le=2), db: Session = Depends(get_db)):
    issued = db.scalar(select(func.max(Forecast.issued_at)).where(Forecast.horizon == horizon))
    if issued is None:
        return {"issued_at": None, "horizon": horizon, "valid_date": None, "mode": None, "completeness": 0, "items": []}
    names = {r.id: r.name for r in db.execute(select(SubBasin)).scalars()}
    rows = db.execute(select(Forecast).where(Forecast.horizon == horizon, Forecast.issued_at == issued).order_by(Forecast.subbasin_id)).scalars().all()
    items = [item(r, names.get(r.subbasin_id, str(r.subbasin_id))) for r in rows]
    mode = "rule" if any(i["mode"] == "rule" for i in items) else (items[0]["mode"] if items else None)
    return {"issued_at": iso(issued), "horizon": horizon, "valid_date": rows[0].valid_date if rows else None, "mode": mode,
            "completeness": round(sum(i["completeness"] for i in items) / max(len(items), 1), 3), "items": items}


@router.get("/forecasts/subbasin/{sid}")
def detail(sid: int, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    sb = db.get(SubBasin, sid)
    if not sb:
        raise HTTPException(404, "Sub-basin not found")
    issued = db.scalar(select(func.max(Forecast.issued_at)).where(Forecast.subbasin_id == sid))
    latest_items, rain, soil, runoff, trend = {}, [], None, None, []
    if issued:
        for h in (1, 2):
            f = db.execute(select(Forecast).where(Forecast.subbasin_id == sid, Forecast.horizon == h, Forecast.issued_at == issued)).scalar_one_or_none()
            if f:
                latest_items[f"h{h}"] = item(f, sb.name)
        snap = db.execute(select(FeatureSnapshot).where(FeatureSnapshot.subbasin_id == sid, FeatureSnapshot.issued_at == issued)).scalar_one_or_none()
        if snap:
            rain = snap.data.get("rain_series", [])
            if snap.data.get("soil_moisture_pct") is not None:
                soil = {"current_pct": round(snap.data["soil_moisture_pct"], 1), "dry_pct": s.soil_dry_pct, "trigger_pct": s.soil_trigger_pct}
        h1 = latest_items.get("h1")
        if h1 and h1["drivers"].get("runoff_percentile") is not None:
            runoff = {"percentile": round(h1["drivers"]["runoff_percentile"] * 100, 1), "watch_pct": s.runoff_watch_pct, "severe_pct": s.runoff_severe_pct}
        past = db.execute(select(Forecast).where(Forecast.subbasin_id == sid, Forecast.horizon == 1, Forecast.issued_at < issued)
                          .order_by(Forecast.issued_at.desc()).limit(3)).scalars().all()
        for f in reversed(past):
            trend.append({"date": f.valid_date, "kind": "past", "p": round(f.probability, 4), "lo": f.ci_low, "hi": f.ci_high})
        for h in (1, 2):
            f = latest_items.get(f"h{h}")
            if f:
                fc = db.execute(select(Forecast.valid_date).where(Forecast.subbasin_id == sid, Forecast.horizon == h, Forecast.issued_at == issued)).scalar_one()
                trend.append({"date": fc, "kind": "forecast", "p": f["probability"], "lo": f["ci_low"], "hi": f["ci_high"]})
    assets = [{"id": a.id, "name": a.name, "kind": a.kind, "lat": a.lat, "lon": a.lon, "note": a.note}
              for a in db.execute(select(Asset).where(Asset.subbasin_id == sid)).scalars()]
    return {"subbasin": sb.props, "latest": latest_items, "rainfall_series": rain, "trend": trend, "soil": soil, "runoff": runoff, "assets": assets}


@router.get("/forecasts/history")
def history(subbasin_id: int, days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    since = utcnow() - timedelta(days=days)
    rows = db.execute(select(Forecast).where(Forecast.subbasin_id == subbasin_id, Forecast.issued_at >= since)
                      .order_by(Forecast.issued_at)).scalars().all()
    return [{"issued_at": iso(r.issued_at), "horizon": r.horizon, "probability": round(r.probability, 4), "level": r.level} for r in rows]
