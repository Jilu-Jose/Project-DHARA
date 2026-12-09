"""Demo data seeder — called at startup when DEMO_MODE=true.

Populates the database with realistic-looking synthetic data so every UI page
shows content without real satellite feeds or a trained model.

What is seeded:
  - Sub-basins (from the real GeoJSON already in the repo)
  - 7 days of past PipelineRuns (status ok, two runs/day at 00:30 and 12:30 IST)
  - Forecasts + FeatureSnapshots for every past run
  - 2 Watch + 2 Warning alerts in various workflow states (draft / approved / dispatched)
  - 5 flood event reports (mix of verified / unverified)
  - 1 admin user + 1 official user (for testing role-gated UI flows)
  - Threshold overrides for two sub-basins

All probabilities are computed with the real Stage-3 bundle so the numbers are
consistent with the model's isotonic calibration. If the bundle is unavailable the
fallback rule score is used instead.
"""
from __future__ import annotations

import json
import logging
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import audit as audit_mod
from .alerting import build_messages, ist_day_bounds
from .bundle import Bundle
from .config import Settings
from .levels import level_for
from .models import (
    Alert, AuditLog, FeatureSnapshot, FloodEvent,
    Forecast, PipelineRun, SubBasin, ThresholdConfig, User,
)
from .rule import rule_score
from .security import hash_password

log = logging.getLogger("dhara.demo")

IST = timezone(timedelta(hours=5, minutes=30))

# ── deterministic RNG ────────────────────────────────────────────────────────
_RNG = random.Random(2024_07_15)

# ── fixed demo scenario ──────────────────────────────────────────────────────
# Sub-basin IDs that look "active" in the demo
WATCH_SBS = [5, 12]
WARNING_SBS = [7, 19]
ELEVATED_SBS = WATCH_SBS + WARNING_SBS + [3, 9, 23, 31]


def _monsoon_rain(sid: int, day_offset: int) -> float:
    """Deterministic daily rainfall (mm) for a sub-basin and day offset from today."""
    base = 18.0 + 6.0 * math.sin(math.pi * sid / 20)
    wave = 12.0 * math.sin(2 * math.pi * (day_offset + sid) / 7)
    noise = _RNG.gauss(0, 4)
    return max(0.0, base + wave + noise)


def _features(sid: int, day_offset: int) -> dict:
    r24 = _monsoon_rain(sid, day_offset)
    r72 = r24 + _monsoon_rain(sid, day_offset - 1) + _monsoon_rain(sid, day_offset - 2)
    api = r24 * 0.85 + _monsoon_rain(sid, day_offset - 1) * 0.72 + _monsoon_rain(sid, day_offset - 2) * 0.61
    fc_h1 = max(0.0, r24 * _RNG.uniform(0.6, 1.4))
    fc_h2 = max(0.0, fc_h1 * _RNG.uniform(0.5, 1.3))
    rain_pct = min(1.0, r24 / 110.0)
    soil = min(100.0, 32.0 + 0.55 * api)
    runoff_pct = min(1.0, (api / 180.0) ** 1.6)
    if sid in ELEVATED_SBS:
        rain_pct = min(1.0, rain_pct * 1.6)
        runoff_pct = min(1.0, runoff_pct * 1.8)
        fc_h1 = min(250.0, fc_h1 * 1.5)
    slope = 20.0 + (sid % 15)
    rain_series: list[dict] = []
    base_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for d in range(-3, 0):
        for h in range(0, 24, 6):
            t = base_day + timedelta(days=d, hours=h + 6)
            rain_series.append({
                "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "kind": "observed",
                "mm": round(max(0.0, _monsoon_rain(sid, d) / 4 + _RNG.gauss(0, 1)), 2),
            })
    for d, h_step in [(0, 6), (0, 12), (0, 18), (1, 6)]:
        t = base_day + timedelta(days=d, hours=h_step)
        rain_series.append({
            "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "kind": "forecast",
            "mm": round(max(0.0, fc_h1 / 4 + _RNG.gauss(0, 2)), 2),
        })
    return {
        "rain_24h_mm": round(r24, 1),
        "rain_72h_mm": round(r72, 1),
        "api_mm": round(api, 1),
        "rain_pct": round(rain_pct, 3),
        "forecast_rain_mm_h1": round(fc_h1, 1),
        "forecast_rain_mm_h2": round(fc_h2, 1),
        "soil_moisture_pct": round(soil, 1),
        "runoff_pct": round(runoff_pct, 3),
        "slope_deg": round(slope, 1),
        "completeness": 0.95 if sid not in ELEVATED_SBS else 1.0,
        "rain_series": rain_series,
    }


def _prob(bundle: Bundle | None, sid: int, h: int, feats: dict, s: Settings) -> tuple[float, float, float, str]:
    if bundle and str(h) in bundle.heads:
        ff = {**feats, "forecast_rain_mm": feats.get(f"forecast_rain_mm_h{h}", 0.0)}
        need = bundle.needs(h)
        if all(ff.get(k) is not None for k in need):
            p, lo, hi = bundle.predict(h, ff)
            return p, lo, hi, bundle.mode
    p = rule_score(feats.get("rain_24h_mm", 0), feats.get(f"forecast_rain_mm_h{h}", 0))
    return p, p, p, "rule"


def _sources_ok() -> dict:
    return {
        "imerg_early": {"status": "demo", "detail": "Synthetic rainfall — DEMO_MODE"},
        "ifs_open": {"status": "demo", "detail": "Synthetic forecast — DEMO_MODE"},
        "smap_l4": {"status": "demo", "detail": "Synthetic soil moisture — DEMO_MODE"},
        "era5_land": {"status": "ok", "detail": "Training only"},
        "hydrobasins": {"status": "ok", "detail": "39 sub-basin polygons loaded"},
        "nasadem": {"status": "ok", "detail": "Static terrain attributes loaded"},
        "hiflo_dat": {"status": "ok", "detail": "Historical event inventory frozen"},
    }


def seed_demo(db: Session, s: Settings) -> None:
    """Insert all demo data. Safe to call multiple times — skips if data already present."""
    if db.scalar(select(func.count()).select_from(Forecast)) > 0:
        log.info("demo data already present — skipping")
        return

    log.info("seeding demo data …")

    # ── 1. sub-basins ────────────────────────────────────────────────────────
    gj_path = Path(__file__).parent / "data" / "beas_subbasins.geojson"
    if db.scalar(select(func.count()).select_from(SubBasin)) == 0 and gj_path.exists():
        gj = json.loads(gj_path.read_text(encoding="utf-8"))
        for f in gj["features"]:
            p = f["properties"]
            db.add(SubBasin(id=int(p["id"]), name=str(p["name"]),
                            name_hi=p.get("name_hi"), props=p, geometry=f["geometry"]))
        db.flush()
        log.info("loaded %d sub-basins", len(gj["features"]))

    sbs = list(db.execute(select(SubBasin).order_by(SubBasin.id)).scalars())
    if not sbs:
        log.warning("no sub-basins found — demo data will be empty")
        return

    # ── 2. users ─────────────────────────────────────────────────────────────
    if db.scalar(select(func.count()).select_from(User)) == 0:
        db.add(User(email=s.admin_email, full_name="Administrator",
                    role="admin", password_hash=hash_password(s.admin_password)))
        db.add(User(email="official@dhara.demo", full_name="Demo Official",
                    role="official", password_hash=hash_password(s.admin_password)))
        db.flush()

    # ── 3. bundle (optional — fall back to rule if absent) ───────────────────
    bundle = Bundle.load(s.model_path)

    # ── 4. pipeline runs + forecasts + feature snapshots (last 7 days) ───────
    now_utc = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    watch_t, warn_t = (bundle.thresholds["watch"], bundle.thresholds["warning"]) if bundle else (s.watch_threshold, s.warning_threshold)

    run_times: list[datetime] = []
    for d in range(7, -1, -1):
        base = (now_utc - timedelta(days=d)).replace(hour=0, minute=0, second=0, microsecond=0)
        for h_offset in (0, 12):
            rt = base + timedelta(hours=h_offset, minutes=30)
            if rt <= now_utc:
                run_times.append(rt.astimezone(timezone.utc))

    ist_today = now_utc.astimezone(IST).date()
    for issued in run_times:
        day_offset = (issued.astimezone(IST).date() - ist_today).days
        t0 = issued.timestamp()

        for sb in sbs:
            feats = _features(sb.id, day_offset)
            db.add(FeatureSnapshot(issued_at=issued, subbasin_id=sb.id, data=feats))
            for h in (1, 2):
                p, lo, hi, mode = _prob(bundle, sb.id, h, feats, s)
                lvl = level_for(p, watch_t, warn_t)
                vdate = (issued.astimezone(IST).date() + timedelta(days=h)).isoformat()
                db.add(Forecast(
                    issued_at=issued, subbasin_id=sb.id, horizon=h,
                    valid_date=vdate, probability=round(p, 4),
                    ci_low=round(lo, 4), ci_high=round(hi, 4),
                    level=lvl, mode=mode, completeness=feats["completeness"],
                    drivers={
                        "rain_24h_mm": round(feats["rain_24h_mm"], 1),
                        "rain_72h_mm": round(feats["rain_72h_mm"], 1),
                        "forecast_rain_mm": round(feats.get(f"forecast_rain_mm_h{h}", 0), 1),
                        "soil_moisture_pct": round(feats["soil_moisture_pct"], 1),
                        "api_mm": round(feats["api_mm"], 1),
                        "runoff_percentile": round(feats["runoff_pct"], 3),
                    },
                    model_version=bundle.version if bundle else "DEMO-rule",
                ))

        db.add(PipelineRun(
            issued_at=issued, status="ok", completeness=0.95,
            duration_s=round(2.4 + _RNG.uniform(0, 1.2), 2),
            sources=_sources_ok(),
        ))

    db.flush()

    # ── 5. alerts in different workflow states ────────────────────────────────
    latest_issued = run_times[-1]
    ist_day = latest_issued.astimezone(IST).date()

    def _make_alert(sb_id: int, lvl: int, h: int, status: str,
                    decided_by: str | None = None, dispatched: bool = False) -> Alert:
        p_base = warn_t + 0.12 if lvl == 2 else watch_t + 0.06
        p = round(min(0.98, p_base + _RNG.uniform(0, 0.08)), 4)
        vdate = (ist_day + timedelta(days=h)).isoformat()
        vf, vt = ist_day_bounds(vdate)
        sb = db.get(SubBasin, sb_id)
        name = sb.name if sb else str(sb_id)
        en, hi_msg = build_messages(name, None, lvl, p, vdate)
        a = Alert(
            subbasin_id=sb_id, level=lvl, probability=p,
            ci_low=round(p - 0.05, 4), ci_high=round(min(0.99, p + 0.07), 4),
            horizon=h, status=status, valid_from=vf, valid_to=vt,
            message_en=en, message_hi=hi_msg,
            channels=["log"] if not dispatched else ["log", "webhook"],
            model_version=bundle.version if bundle else "DEMO-rule",
            mode=bundle.mode if bundle else "rule",
            completeness=1.0,
            created_at=latest_issued,
        )
        if decided_by:
            a.decided_by = decided_by
            a.decided_at = latest_issued + timedelta(minutes=5)
        if dispatched:
            a.dispatched_at = latest_issued + timedelta(minutes=8)
            a.dispatch_results = [{"channel": "log", "ok": True, "detail": "DEMO dispatch logged"}]
        return a

    alerts = [
        _make_alert(WARNING_SBS[0], 2, 1, "draft"),
        _make_alert(WARNING_SBS[1], 2, 1, "approved", decided_by="Demo Official"),
        _make_alert(WATCH_SBS[0], 1, 1, "dispatched",
                    decided_by="Demo Official", dispatched=True),
        _make_alert(WATCH_SBS[1], 1, 2, "draft"),
    ]
    for a in alerts:
        db.add(a)
    db.flush()

    # ── 6. flood event reports ────────────────────────────────────────────────
    official_user = db.scalar(select(User).where(User.role == "official"))
    for i, (sb_id, days_ago, severity, verified) in enumerate([
        (7,  1, "warning", True),
        (19, 2, "warning", True),
        (5,  3, "watch",   False),
        (12, 5, "watch",   False),
        (23, 7, "warning", True),
    ]):
        event_date = (ist_today - timedelta(days=days_ago)).isoformat()
        db.add(FloodEvent(
            subbasin_id=sb_id,
            reported_by=official_user.id if official_user else None,
            event_date=event_date,
            severity=severity,
            source="field_report" if i % 2 == 0 else "sdma",
            note=f"Demo event {i + 1}: {'verified observation' if verified else 'pending verification'}",
            verified=verified,
        ))

    # ── 7. threshold overrides for two sub-basins ─────────────────────────────
    for sb_id, w, wn in [(7, 0.20, 0.42), (19, 0.18, 0.38)]:
        db.add(ThresholdConfig(subbasin_id=sb_id, watch=w, warning=wn, updated_by="system-demo"))

    db.commit()
    log.info("demo data seeded: %d run slots × %d sub-basins, %d alerts, 5 events",
             len(run_times), len(sbs), len(alerts))
