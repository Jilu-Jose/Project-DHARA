"""Issue-time pipeline: features -> model/rule -> forecasts -> alert drafts. Idempotent per issue time."""
from __future__ import annotations
import logging
import time
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import audit
from .alerting import build_messages, ist_day_bounds
from .bundle import Bundle
from .config import Settings
from .levels import level_for
from .models import Alert, FeatureSnapshot, Forecast, PipelineRun, SubBasin, ThresholdConfig
from .providers import IST, NoLiveFeed, get_provider
from .rule import rule_score

log = logging.getLogger("dhara.pipeline")
_bundle_cache: dict = {"mtime": None, "bundle": None}


def get_bundle(s: Settings) -> Bundle | None:
    f = s.model_path / "model_bundle.json"
    mtime = f.stat().st_mtime if f.exists() else None
    if _bundle_cache["mtime"] != mtime:
        _bundle_cache.update(mtime=mtime, bundle=Bundle.load(s.model_path) if mtime else None)
    return _bundle_cache["bundle"]


def thresholds(s: Settings, b: Bundle | None) -> tuple[float, float]:
    t = b.thresholds if b else {"watch": s.watch_threshold, "warning": s.warning_threshold}
    return float(t["watch"]), float(t["warning"])


def thresholds_for(db: Session, s: Settings, b: Bundle | None, sid: int | None = None) -> tuple[float, float]:
    if sid is not None:
        row = db.execute(select(ThresholdConfig).where(ThresholdConfig.subbasin_id == sid)).scalar_one_or_none()
        if row:
            return float(row.watch), float(row.warning)
    g = db.execute(select(ThresholdConfig).where(ThresholdConfig.subbasin_id.is_(None))).scalar_one_or_none()
    if g:
        return float(g.watch), float(g.warning)
    return thresholds(s, b)


def _snapshot_data(f: dict) -> dict:
    return {k: v for k, v in f.items()}


def compute(db: Session, s: Settings, issued_at: datetime, create_alerts: bool = True, actor: str = "system") -> dict:
    t0 = time.time()
    sbs = [{"id": r.id, "props": r.props, "geometry": r.geometry} for r in db.execute(select(SubBasin).order_by(SubBasin.id)).scalars()]
    if not sbs:
        msg = "No sub-basins loaded; load real polygons via scripts/load_subbasins.py"
        db.add(PipelineRun(issued_at=issued_at, status="error", completeness=0, duration_s=time.time() - t0, sources={}, message=msg))
        audit.log(db, actor, "pipeline.error", "pipeline", issued_at.isoformat(), {"error": msg})
        db.commit()
        return {"status": "error", "message": msg, "issued_at": issued_at.isoformat(), "n_forecasts": 0, "n_alert_drafts": 0}
    bundle = get_bundle(s)
    watch, warning = thresholds(s, bundle)
    try:
        res = get_provider(s.demo_mode).get(sbs, issued_at)
    except NoLiveFeed as e:
        db.add(PipelineRun(issued_at=issued_at, status="error", completeness=0, duration_s=time.time() - t0, sources={}, message=str(e)))
        audit.log(db, actor, "pipeline.error", "pipeline", issued_at.isoformat(), {"error": str(e)})
        db.commit()
        return {"status": "error", "message": str(e), "issued_at": issued_at.isoformat(), "n_forecasts": 0, "n_alert_drafts": 0}
    feats, sources = res["features"], res.get("sources", {})
    # idempotency: replace rows of the same issue time
    for model in (Forecast, FeatureSnapshot):
        for row in db.execute(select(model).where(model.issued_at == issued_at)).scalars():
            db.delete(row)
    n_fc = n_dr = 0
    comp_all = []
    ist_day = issued_at.astimezone(IST).date()
    for sb in sbs:
        f = feats.get(sb["id"])
        if not f:
            continue
        comp_all.append(float(f.get("completeness", 1.0)))
        db.add(FeatureSnapshot(issued_at=issued_at, subbasin_id=sb["id"], data=_snapshot_data(f)))
        for h in (1, 2):
            ff = {**f, "forecast_rain_mm": f.get(f"forecast_rain_mm_h{h}")}
            mode, p, lo, hi = "rule", None, None, None
            if bundle and str(h) in bundle.heads:
                need = bundle.needs(h)
                if all(ff.get(k) is not None for k in need):
                    p, lo, hi = bundle.predict(h, ff)
                    mode = bundle.mode
            if p is None:
                p = rule_score(float(ff.get("rain_24h_mm") or 0), float(ff.get("forecast_rain_mm") or 0))
            sb_watch, sb_warn = thresholds_for(db, s, bundle, sb["id"])
            lvl = level_for(p, sb_watch, sb_warn)
            vdate = (ist_day + timedelta(days=h)).isoformat()
            rp = ff.get("runoff_pct") if mode == "full" else None
            drivers = {"rain_24h_mm": _r(ff.get("rain_24h_mm")), "rain_72h_mm": _r(ff.get("rain_72h_mm")),
                       "forecast_rain_mm": _r(ff.get("forecast_rain_mm")), "soil_moisture_pct": _r(ff.get("soil_moisture_pct")),
                       "api_mm": _r(ff.get("api_mm")), "runoff_percentile": _r(rp, 3)}
            db.add(Forecast(issued_at=issued_at, subbasin_id=sb["id"], horizon=h, valid_date=vdate, probability=float(p),
                            ci_low=lo, ci_high=hi, level=lvl, mode=mode, completeness=float(f.get("completeness", 1.0)), drivers=drivers,
                            model_version=bundle.version if bundle and mode != "rule" else ("rule-b1" if mode == "rule" else "")))
            n_fc += 1
            if create_alerts and lvl >= 1 and (h == 1 or lvl == 2):
                n_dr += _maybe_draft(db, s, sb, h, vdate, lvl, p, lo, hi, mode, bundle, float(f.get("completeness", 1.0)))
    comp = sum(comp_all) / len(comp_all) if comp_all else 0.0
    db.add(PipelineRun(issued_at=issued_at, status="ok", completeness=comp, duration_s=time.time() - t0, sources=sources))
    audit.log(db, actor, "pipeline.run", "pipeline", issued_at.isoformat(), {"n_forecasts": n_fc, "n_alert_drafts": n_dr, "completeness": round(comp, 3)})
    db.commit()
    return {"status": "ok", "issued_at": issued_at.isoformat(), "n_forecasts": n_fc, "n_alert_drafts": n_dr}


def _r(v, nd=1):
    return None if v is None else round(float(v), nd)


def _maybe_draft(db, s, sb, h, vdate, lvl, p, lo, hi, mode, bundle, completeness) -> int:
    vf, vt = ist_day_bounds(vdate)
    existing = db.execute(select(Alert).where(Alert.subbasin_id == sb["id"], Alert.valid_from == vf,
                                              Alert.status.in_(["draft", "approved", "dispatched"]))).scalars().all()
    if any(a.level >= lvl for a in existing):
        return 0
    en, hi_msg = build_messages(sb["props"]["name"], sb["props"].get("name_hi"), lvl, p, vdate)
    a = Alert(subbasin_id=sb["id"], level=lvl, probability=float(p), ci_low=lo, ci_high=hi, horizon=h, status="draft", valid_from=vf,
              valid_to=vt, message_en=en, message_hi=hi_msg, channels=["log"], model_version=bundle.version if bundle and mode != "rule" else "rule-b1",
              mode=mode, completeness=completeness)
    db.add(a)
    db.flush()
    audit.log(db, "system", "alert.draft", "alert", a.id, {"subbasin": sb["props"]["name"], "level": lvl, "p": round(p, 3), "horizon": h})
    return 1


def run_pipeline(db: Session, s: Settings, actor: str = "system") -> dict:
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    return compute(db, s, now, True, actor)
