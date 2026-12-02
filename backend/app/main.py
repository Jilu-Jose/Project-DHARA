import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from . import db as dbm
from .config import get_settings
from .pipeline import run_pipeline
from .routers import admin, alerts, auth, events, forecasts, system
from .seed import check_production_safety, seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("dhara")


def _scheduled(app_settings):
    Session = dbm.session_factory()
    with Session() as db:
        try:
            r = run_pipeline(db, app_settings)
            log.info("scheduled run: %s", r)
        except Exception:
            log.exception("scheduled pipeline run failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    check_production_safety(s)
    dbm.init_engine()
    dbm.Base.metadata.create_all(dbm.get_engine())
    Session = dbm.session_factory()
    with Session() as db:
        seed(db, s)
    sched = None
    if s.scheduler_enabled:
        from apscheduler.schedulers.background import BackgroundScheduler
        from .providers import IST
        sched = BackgroundScheduler(timezone=IST)
        sched.add_job(_scheduled, "cron", hour=s.schedule_hours_ist, minute=5, args=[s], id="issue", misfire_grace_time=1800, coalesce=True)
        sched.start()
        log.info("scheduler on: issue hours (IST) %s", s.schedule_hours_ist)
    yield
    if sched:
        sched.shutdown(wait=False)


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="DHARA API", version=s.app_version, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_list, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
    for r in (system.router, forecasts.router, auth.router, alerts.router, admin.router, events.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
