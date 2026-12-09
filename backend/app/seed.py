import json
import logging
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config import Settings, DEFAULT_SECRET
from .models import SubBasin, User
from .security import hash_password

log = logging.getLogger("dhara.seed")


def check_production_safety(s: Settings) -> None:
    if s.demo_mode:
        log.info("DEMO_MODE is ON — skipping production safety checks")
        return
    problems = []
    if s.secret_key == DEFAULT_SECRET or len(s.secret_key) < 32:
        problems.append("SECRET_KEY must be set to a random string of >= 32 chars")
    if not s.admin_password or s.admin_password == "dhara-admin" or len(s.admin_password) < 12:
        problems.append("ADMIN_PASSWORD must be set (>= 12 chars)")
    if problems:
        raise RuntimeError("Refusing to start with insecure defaults: " + "; ".join(problems))


def load_subbasins(db: Session, path, replace: bool = False) -> int:
    gj = json.load(open(path, encoding="utf-8"))
    if replace:
        db.query(SubBasin).delete()
    n = 0
    for f in gj["features"]:
        p = f["properties"]
        row = db.get(SubBasin, p["id"])
        if row is None:
            db.add(SubBasin(id=p["id"], name=p["name"], name_hi=p.get("name_hi"), props=p, geometry=f["geometry"]))
            n += 1
        else:
            row.name, row.name_hi, row.props, row.geometry = p["name"], p.get("name_hi"), p, f["geometry"]
    db.commit()
    return n


def seed(db: Session, s: Settings) -> None:
    from .demo_seed import seed_demo
    if s.demo_mode:
        seed_demo(db, s)
        return
    if db.scalar(select(func.count()).select_from(SubBasin)) == 0:
        if s.geojson_file and s.geojson_file.is_file():
            n = load_subbasins(db, s.geojson_file)
            log.info("loaded %d sub-basins from %s", n, s.geojson_file)
        else:
            log.warning("no sub-basin GeoJSON configured/found; load real polygons via scripts/load_subbasins.py")
    if db.scalar(select(func.count()).select_from(User)) == 0:
        db.add(User(email=s.admin_email, full_name="Administrator", role="admin", password_hash=hash_password(s.admin_password)))
        db.commit()
