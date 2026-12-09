from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import audit
from ..config import Settings, get_settings
from ..db import get_db
from ..deps import require
from ..models import AuditLog, SubBasin, ThresholdConfig, User, utcnow
from ..pipeline import get_bundle, run_pipeline, thresholds
from ..security import hash_password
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


@router.post("/demo/reseed")
def demo_reseed(db: Session = Depends(get_db), user: User = Depends(require("admin")), s: Settings = Depends(get_settings)):
    """Demo only: wipe and re-seed synthetic data to refresh the UI with new timestamps."""
    if not s.demo_mode:
        raise HTTPException(403, "Only available in DEMO_MODE")
    from ..models import Alert, AuditLog, FeatureSnapshot, FloodEvent, Forecast, PipelineRun, ThresholdConfig
    from ..demo_seed import seed_demo
    for model in (Alert, FeatureSnapshot, Forecast, PipelineRun, FloodEvent, ThresholdConfig, AuditLog):
        db.query(model).delete()
    db.commit()
    seed_demo(db, s)
    return {"status": "reseeded"}


class ThresholdIn(BaseModel):
    subbasin_id: int | None = None
    watch: float = Field(gt=0.0, lt=1.0)
    warning: float = Field(gt=0.0, le=1.0)


@router.get("/admin/thresholds", dependencies=[Depends(require("official"))])
def get_thresholds(db: Session = Depends(get_db), s: Settings = Depends(get_settings)):
    w, wn = thresholds(s, get_bundle(s))
    rows = db.execute(select(ThresholdConfig)).scalars().all()
    return {
        "default": {"watch": w, "warning": wn},
        "overrides": [{"subbasin_id": r.subbasin_id, "watch": r.watch, "warning": r.warning, "updated_by": r.updated_by, "updated_at": iso(r.updated_at)} for r in rows],
    }


@router.put("/admin/thresholds")
def set_threshold(body: ThresholdIn, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    if not (body.watch < body.warning):
        raise HTTPException(422, "watch threshold must be < warning threshold")
    if body.subbasin_id is not None and not db.get(SubBasin, body.subbasin_id):
        raise HTTPException(404, "Sub-basin not found")
    q = select(ThresholdConfig).where(ThresholdConfig.subbasin_id.is_(None) if body.subbasin_id is None else ThresholdConfig.subbasin_id == body.subbasin_id)
    row = db.execute(q).scalar_one_or_none()
    if row is None:
        row = ThresholdConfig(subbasin_id=body.subbasin_id, watch=body.watch, warning=body.warning, updated_by=user.email)
        db.add(row)
    else:
        row.watch, row.warning, row.updated_by, row.updated_at = body.watch, body.warning, user.email, utcnow()
    audit.log(db, user.email, "threshold.update", "threshold", body.subbasin_id or "global", {"watch": body.watch, "warning": body.warning})
    db.commit()
    return {"subbasin_id": row.subbasin_id, "watch": row.watch, "warning": row.warning}


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field("official", pattern="^(viewer|official|admin)$")
    password: str = Field(min_length=8, max_length=128)


class UserPatch(BaseModel):
    role: str | None = Field(None, pattern="^(viewer|official|admin)$")
    active: bool | None = None


@router.get("/admin/users", dependencies=[Depends(require("admin"))])
def list_users(db: Session = Depends(get_db)):
    return [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "active": u.active}
            for u in db.execute(select(User).order_by(User.id)).scalars()]


@router.post("/admin/users", status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), actor: User = Depends(require("admin"))):
    email = body.email.strip().lower()
    if db.execute(select(User).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(409, "User email already exists")
    u = User(email=email, full_name=body.full_name.strip(), role=body.role, password_hash=hash_password(body.password), active=True)
    db.add(u)
    db.flush()
    audit.log(db, actor.email, "user.create", "user", u.id, {"email": email, "role": body.role})
    db.commit()
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "active": u.active}


@router.patch("/admin/users/{uid}")
def patch_user(uid: int, body: UserPatch, db: Session = Depends(get_db), actor: User = Depends(require("admin"))):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    changes = {}
    if body.role is not None:
        changes["role"] = u.role = body.role
    if body.active is not None:
        changes["active"] = u.active = body.active
    audit.log(db, actor.email, "user.update", "user", u.id, changes)
    db.commit()
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "active": u.active}
