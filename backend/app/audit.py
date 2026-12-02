"""Append-only, hash-chained audit log (tamper-evident): hash_n = SHA256(hash_{n-1} || canonical(entry))."""
import hashlib, json
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import AuditLog

GENESIS = "0" * 64


def _digest(prev: str, ts: datetime, actor: str, action: str, entity: str, entity_id: str, detail: dict) -> str:
    body = json.dumps({"ts": ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f"), "actor": actor, "action": action,
                       "entity": entity, "entity_id": entity_id, "detail": detail}, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256((prev + body).encode()).hexdigest()


def log(db: Session, actor: str, action: str, entity: str, entity_id, detail: dict | None = None) -> AuditLog:
    last = db.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).scalar_one_or_none()
    prev = last.hash if last else GENESIS
    ts = datetime.now(timezone.utc)
    detail = json.loads(json.dumps(detail or {}, default=str))
    entry = AuditLog(ts=ts, actor=actor, action=action, entity=entity, entity_id=str(entity_id), detail=detail,
                     prev_hash=prev, hash=_digest(prev, ts, actor, action, entity, str(entity_id), detail))
    db.add(entry)
    db.flush()
    return entry


def verify(db: Session) -> dict:
    prev, n = GENESIS, 0
    for e in db.execute(select(AuditLog).order_by(AuditLog.id)).scalars():
        ts = e.ts if e.ts.tzinfo else e.ts.replace(tzinfo=timezone.utc)
        if e.prev_hash != prev or e.hash != _digest(prev, ts, e.actor, e.action, e.entity, e.entity_id, e.detail):
            return {"valid": False, "checked": n, "first_bad_id": e.id}
        prev, n = e.hash, n + 1
    return {"valid": True, "checked": n, "first_bad_id": None}
