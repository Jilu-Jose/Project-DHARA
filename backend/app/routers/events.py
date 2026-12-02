"""Observed flood event reporting (UC-06 / FR-19) and period report export (UC-13 / FR-20)."""
from __future__ import annotations
import csv, io
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import audit
from ..db import get_db
from ..deps import current_user, require
from ..levels import NAMES
from ..models import Alert, FloodEvent, Forecast, SubBasin, User, utcnow
from .forecasts import iso

router = APIRouter(tags=["events"])


class EventIn(BaseModel):
    subbasin_id: int
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    severity: str = Field("warning", pattern="^(watch|warning|severe)$")
    source: str = Field("field_report", max_length=100)
    note: str | None = Field(None, max_length=1000)


class VerifyIn(BaseModel):
    verified: bool = True


def _ev_out(e: FloodEvent) -> dict:
    return {
        "id": e.id, "subbasin_id": e.subbasin_id, "event_date": e.event_date,
        "severity": e.severity, "source": e.source, "note": e.note,
        "verified": e.verified, "reported_by": e.reported_by, "created_at": iso(e.created_at),
    }


@router.get("/events", dependencies=[Depends(current_user)])
def list_events(verified: bool | None = None, db: Session = Depends(get_db)):
    q = select(FloodEvent).order_by(FloodEvent.event_date.desc(), FloodEvent.id.desc())
    if verified is not None:
        q = q.where(FloodEvent.verified == verified)
    return [_ev_out(e) for e in db.execute(q).scalars()]


@router.post("/events", status_code=201)
def report_event(body: EventIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not db.get(SubBasin, body.subbasin_id):
        raise HTTPException(404, "Sub-basin not found")
    ev = FloodEvent(
        subbasin_id=body.subbasin_id, reported_by=user.id, event_date=body.event_date,
        severity=body.severity, source=body.source, note=body.note, verified=False,
    )
    db.add(ev)
    db.flush()
    audit.log(db, user.email, "event.report", "flood_event", ev.id, {"subbasin_id": body.subbasin_id, "date": body.event_date})
    db.commit()
    return _ev_out(ev)


@router.patch("/events/{eid}/verify")
def verify_event(eid: int, body: VerifyIn, db: Session = Depends(get_db), user: User = Depends(require("official"))):
    ev = db.get(FloodEvent, eid)
    if not ev:
        raise HTTPException(404, "Event not found")
    ev.verified = body.verified
    audit.log(db, user.email, "event.verify", "flood_event", ev.id, {"verified": body.verified})
    db.commit()
    return _ev_out(ev)


@router.get("/reports/export", dependencies=[Depends(require("official"))])
def export_report(days: int = Query(7, ge=1, le=365), db: Session = Depends(get_db)):
    since = utcnow() - timedelta(days=days)
    names = {r.id: r.name for r in db.execute(select(SubBasin)).scalars()}
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["record_type", "timestamp_utc", "subbasin_id", "subbasin_name", "horizon", "valid_date", "probability", "level", "mode", "status"])
    for f in db.execute(select(Forecast).where(Forecast.issued_at >= since).order_by(Forecast.issued_at.desc())).scalars():
        w.writerow(["forecast", iso(f.issued_at), f.subbasin_id, names.get(f.subbasin_id, ""), f.horizon, f.valid_date, round(f.probability, 4), NAMES[f.level], f.mode, "issued"])
    for a in db.execute(select(Alert).where(Alert.created_at >= since).order_by(Alert.created_at.desc())).scalars():
        w.writerow(["alert", iso(a.created_at), a.subbasin_id, names.get(a.subbasin_id, ""), a.horizon, a.valid_from.strftime("%Y-%m-%d"), round(a.probability, 4), NAMES[a.level], a.mode, a.status])
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="dhara_report.csv"'})
