from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import audit
from ..config import Settings, get_settings
from ..db import get_db
from ..deps import require
from ..models import AuditLog, User
from ..pipeline import run_pipeline
from .forecasts import iso

router = APIRouter(tags=["admin"])


@router.get("/audit", dependencies=[Depends(require("official"))])
def audit_list(limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    rows = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).scalars().all()
    return [{"id": r.id, "ts": iso(r.ts), "actor": r.actor, "action": r.action, "entity": r.entity, "entity_id": r.entity_id,
             "detail": r.detail, "hash": r.hash, "prev_hash": r.prev_hash} for r in rows]


@router.get("/audit/verify", dependencies=[Depends(require("official"))])
def audit_verify(db: Session = Depends(get_db)):
    return audit.verify(db)


@router.post("/pipeline/run")
def pipeline_run(db: Session = Depends(get_db), user: User = Depends(require("admin")), s: Settings = Depends(get_settings)):
    return run_pipeline(db, s, actor=user.email)
