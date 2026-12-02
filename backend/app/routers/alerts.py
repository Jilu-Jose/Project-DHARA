from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .. import audit
from ..alerting import available_channels, cap_xml, dispatch
from ..config import Settings, get_settings
from ..db import get_db
from ..deps import require
from ..levels import NAMES
from ..models import Alert, SubBasin, User
from ..providers import IST
from .forecasts import iso

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(require("official"))])


def out(a: Alert, name: str) -> dict:
    return {"id": a.id, "subbasin_id": a.subbasin_id, "subbasin_name": name, "level": a.level, "level_name": NAMES[a.level],
            "probability": round(a.probability, 4), "ci_low": a.ci_low, "ci_high": a.ci_high, "horizon": a.horizon, "status": a.status,
            "valid_from": iso(a.valid_from), "valid_to": iso(a.valid_to), "message_en": a.message_en, "message_hi": a.message_hi,
            "channels": a.channels, "model_version": a.model_version, "mode": a.mode, "completeness": a.completeness,
            "created_at": iso(a.created_at), "decided_by": a.decided_by, "decided_at": iso(a.decided_at), "reject_reason": a.reject_reason,
            "dispatch_results": a.dispatch_results or []}


def _name(db, sid):
    sb = db.get(SubBasin, sid)
    return sb.name if sb else str(sid)


def _get(db, aid) -> Alert:
    a = db.get(Alert, aid)
    if not a:
        raise HTTPException(404, "Alert not found")
    return a


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    ist_start = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    q = lambda *c: db.scalar(select(func.count()).select_from(Alert).where(*c))
    return {"pending": q(Alert.status == "draft"), "approved_not_dispatched": q(Alert.status == "approved"),
            "dispatched_today": q(Alert.status == "dispatched", Alert.dispatched_at >= ist_start)}


@router.get("/channels")
def channels(s: Settings = Depends(get_settings)):
    return available_channels(s)


@router.get("")
def list_alerts(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
    if status:
        q = q.where(Alert.status == status)
    return [out(a, _name(db, a.subbasin_id)) for a in db.execute(q).scalars()]


@router.get("/{aid}")
def get_alert(aid: int, db: Session = Depends(get_db)):
    a = _get(db, aid)
    return out(a, _name(db, a.subbasin_id))


class Patch(BaseModel):
    message_en: str | None = Field(None, max_length=1000)
    message_hi: str | None = Field(None, max_length=1500)
    channels: list[str] | None = None


@router.patch("/{aid}")
def edit(aid: int, body: Patch, db: Session = Depends(get_db), user: User = Depends(require("official")), s: Settings = Depends(get_settings)):
    a = _get(db, aid)
    if a.status != "draft":
        raise HTTPException(409, "Only draft alerts can be edited")
    known = {c["key"] for c in available_channels(s)}
    changes = {}
    if body.message_en is not None and body.message_en.strip():
        changes["message_en"] = a.message_en = body.message_en.strip()
    if body.message_hi is not None and body.message_hi.strip():
        changes["message_hi"] = a.message_hi = body.message_hi.strip()
    if body.channels is not None:
        if not set(body.channels) <= known:
            raise HTTPException(422, "Unknown channel")
        changes["channels"] = a.channels = body.channels
    audit.log(db, user.email, "alert.edit", "alert", a.id, changes)
    db.commit()
    return out(a, _name(db, a.subbasin_id))


@router.post("/{aid}/approve")
def approve(aid: int, db: Session = Depends(get_db), user: User = Depends(require("official"))):
    a = _get(db, aid)
    if a.status != "draft":
        raise HTTPException(409, f"Alert is {a.status}, only drafts can be approved")
    a.status, a.decided_by, a.decided_at = "approved", user.full_name, datetime.now(timezone.utc)
    audit.log(db, user.email, "alert.approve", "alert", a.id, {"level": a.level, "p": round(a.probability, 3)})
    db.commit()
    return out(a, _name(db, a.subbasin_id))


class Reject(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/{aid}/reject")
def reject(aid: int, body: Reject, db: Session = Depends(get_db), user: User = Depends(require("official"))):
    a = _get(db, aid)
    if a.status != "draft":
        raise HTTPException(409, f"Alert is {a.status}, only drafts can be rejected")
    a.status, a.decided_by, a.decided_at, a.reject_reason = "rejected", user.full_name, datetime.now(timezone.utc), body.reason
    audit.log(db, user.email, "alert.reject", "alert", a.id, {"reason": body.reason})
    db.commit()
    return out(a, _name(db, a.subbasin_id))


class Dispatch(BaseModel):
    channels: list[str] | None = None


@router.post("/{aid}/dispatch")
def do_dispatch(aid: int, body: Dispatch | None = None, db: Session = Depends(get_db), user: User = Depends(require("official")), s: Settings = Depends(get_settings)):
    a = _get(db, aid)
    if a.status not in ("approved",):
        raise HTTPException(409, "Only approved alerts can be dispatched")
    chans = (body.channels if body and body.channels else a.channels) or ["log"]
    conf = {c["key"]: c["configured"] for c in available_channels(s)}
    bad = [c for c in chans if c not in conf or not conf[c]]
    if bad:
        raise HTTPException(422, f"Channel(s) not configured: {', '.join(bad)}")
    res = dispatch(a, chans, s)
    a.dispatch_results = (a.dispatch_results or []) + res
    if any(r["ok"] for r in res):
        a.status, a.dispatched_at = "dispatched", datetime.now(timezone.utc)
    audit.log(db, user.email, "alert.dispatch", "alert", a.id, {"channels": chans, "results": res})
    db.commit()
    return out(a, _name(db, a.subbasin_id))


@router.get("/{aid}/cap")
def cap(aid: int, db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    a = _get(db, aid)
    sb = db.get(SubBasin, a.subbasin_id)
    ring = None
    if sb and sb.geometry.get("type") == "Polygon":
        ring = sb.geometry["coordinates"][0]
    return Response(cap_xml(a, sb.name if sb else str(a.subbasin_id), ring, s), media_type="application/xml")
