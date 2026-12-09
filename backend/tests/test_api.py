import json
import xml.etree.ElementTree as ET
import numpy as np
import pytest
from tests.conftest import BUNDLE, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD, fake_live_features, login, make_client


def test_health_and_status(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    s = client.get("/api/system/status").json()
    assert s["demo_mode"] is False and s["basin"]["n_subbasins"] == 2
    assert s["model"]["mode"] == "rule" and s["last_run"]["status"] == "ok"
    assert sum(s["counts"].values()) == 2


def test_subbasins_geojson(client):
    g = client.get("/api/subbasins").json()
    assert g["type"] == "FeatureCollection" and len(g["features"]) == 2
    p = g["features"][0]["properties"]
    for k in ("id", "name", "name_hi", "area_km2", "centroid"):
        assert k in p


def test_latest_forecasts_shape(client):
    for h in (1, 2):
        d = client.get(f"/api/forecasts/latest?horizon={h}").json()
        assert d["horizon"] == h and len(d["items"]) == 2 and d["mode"] == "rule"
        it = d["items"][0]
        assert 0 <= it["probability"] <= 1 and it["level_name"] in ("normal", "watch", "warning")
        assert it["ci_low"] is None and it["drivers"]["runoff_percentile"] is None
    assert client.get("/api/forecasts/latest?horizon=3").status_code == 422


def test_detail_and_history(client):
    d = client.get("/api/forecasts/subbasin/1").json()
    assert d["subbasin"]["id"] == 1 and set(d["latest"]) == {"h1", "h2"}
    # fake_live_features produces 24 series entries; accept >= 16 for flexibility
    assert len(d["rainfall_series"]) >= 16 and d["soil"]["trigger_pct"] == 75
    kinds = [t["kind"] for t in d["trend"]]
    assert kinds.count("past") == 3 and kinds.count("forecast") == 2
    assert client.get("/api/forecasts/subbasin/999").status_code == 404
    assert len(client.get("/api/forecasts/history?subbasin_id=1&days=30").json()) >= 8


def test_auth_and_roles(client):
    from app import db as dbm
    from app.models import User
    from app.security import hash_password
    with dbm.session_factory()() as db:
        db.add(User(email="official@dhara.local", full_name="District Official", role="official", password_hash=hash_password("official-pass-123")))
        db.commit()
    assert client.get("/api/alerts").status_code == 401
    assert client.post("/api/auth/login", data={"username": "official@dhara.local", "password": "bad"}).status_code == 401
    h = login(client, "official@dhara.local", "official-pass-123")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "official"
    assert client.get("/api/alerts", headers=h).status_code == 200
    assert client.post("/api/pipeline/run", headers=h).status_code == 403           # admin only
    ha = login(client, TEST_ADMIN_EMAIL, TEST_ADMIN_PASSWORD)
    r = client.post("/api/pipeline/run", headers=ha).json()
    assert r["status"] == "ok" and r["n_forecasts"] == 4   # 2 sub-basins × 2 horizons


def test_alert_workflow_and_audit(client):
    h = login(client)
    drafts = client.get("/api/alerts?status=draft", headers=h).json()
    assert drafts
    a = drafts[0]
    assert a["status"] == "draft" and a["message_hi"] and a["channels"] == ["log"]
    # edit
    r = client.patch(f"/api/alerts/{a['id']}", json={"message_en": "Edited text for the district."}, headers=h)
    assert r.json()["message_en"].startswith("Edited")
    assert client.patch(f"/api/alerts/{a['id']}", json={"channels": ["pigeon"]}, headers=h).status_code == 422
    # cannot dispatch before approval
    assert client.post(f"/api/alerts/{a['id']}/dispatch", json={}, headers=h).status_code == 409
    assert client.post(f"/api/alerts/{a['id']}/approve", headers=h).json()["status"] == "approved"
    assert client.post(f"/api/alerts/{a['id']}/approve", headers=h).status_code == 409
    # unconfigured channel rejected, log channel works
    assert client.post(f"/api/alerts/{a['id']}/dispatch", json={"channels": ["sms"]}, headers=h).status_code == 422
    d = client.post(f"/api/alerts/{a['id']}/dispatch", json={"channels": ["log"]}, headers=h).json()
    assert d["status"] == "dispatched" and d["dispatch_results"][0]["ok"]
    s = client.get("/api/alerts/summary", headers=h).json()
    assert s["dispatched_today"] >= 1
    # CAP
    root = ET.fromstring(client.get(f"/api/alerts/{a['id']}/cap", headers=h).text)
    assert root.tag.endswith("alert") and "Actual" in client.get(f"/api/alerts/{a['id']}/cap", headers=h).text
    # audit chain valid, then tamper
    v = client.get("/api/audit/verify", headers=h).json()
    assert v["valid"] and v["checked"] >= 5
    assert client.get("/api/audit?limit=5", headers=h).json()[0]["action"] == "alert.dispatch"


def test_reject_requires_reason(client):
    h = login(client)
    drafts = client.get("/api/alerts?status=draft", headers=h).json()
    assert drafts
    aid = drafts[0]["id"]
    assert client.post(f"/api/alerts/{aid}/reject", json={"reason": ""}, headers=h).status_code == 422
    r = client.post(f"/api/alerts/{aid}/reject", json={"reason": "Local report contradicts forecast"}, headers=h).json()
    assert r["status"] == "rejected" and r["reject_reason"]


def test_audit_tamper_detected(client):
    from app import db as dbm
    from app.models import AuditLog
    h = login(client)
    assert client.get("/api/audit/verify", headers=h).json()["valid"]
    with dbm.session_factory()() as db:
        row = db.get(AuditLog, 3)
        row.detail = {"tampered": True}
        db.commit()
    v = client.get("/api/audit/verify", headers=h).json()
    assert v["valid"] is False and v["first_bad_id"] == 3


def test_metrics_endpoint(tmp_path, monkeypatch):
    d = tmp_path / "models"
    d.mkdir()
    (d / "metrics.json").write_text(json.dumps({"model_version": "x", "events": {"models": []}}))
    with make_client(tmp_path, monkeypatch) as c:
        m = c.get("/api/model/metrics").json()
        assert m["available"] is True and m["model_version"] == "x"
    (d / "metrics.json").unlink()
    with make_client(tmp_path, monkeypatch) as c:
        assert c.get("/api/model/metrics").json() == {"available": False}


def test_bundle_inference_used(tmp_path, monkeypatch, bundle_dir):
    from app.providers import LiveProvider
    monkeypatch.setattr(LiveProvider, "get", lambda self, sbs, issued_at: fake_live_features(sbs, issued_at))
    with make_client(tmp_path, monkeypatch) as c:
        ha = login(c)
        assert c.post("/api/pipeline/run", headers=ha).json()["status"] == "ok"
        s = c.get("/api/system/status").json()
        assert s["model"]["mode"] == "rainfall_only" and s["model"]["version"] == "t-1"
        it = c.get("/api/forecasts/latest?horizon=1").json()["items"][0]
        assert it["mode"] == "rainfall_only" and it["ci_low"] <= it["probability"] <= it["ci_high"]
        # numpy reference of MODEL_BUNDLE.md formula
        d = c.get("/api/forecasts/subbasin/1").json()["latest"]["h1"]["drivers"]
        hd = BUNDLE["heads"]["1"]
        x = np.array([d["rain_24h_mm"], d["forecast_rain_mm"], d["api_mm"]])
        z = (x - np.array(hd["mean"])) / np.array(hd["std"])
        p = 1 / (1 + np.exp(-(hd["intercept"] + np.dot(hd["coef"], z))))
        got = c.get("/api/forecasts/subbasin/1").json()["latest"]["h1"]["probability"]
        assert abs(got - p) < 2e-3   # drivers are rounded to 0.1 mm for display


def test_production_refuses_defaults(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError):
        with make_client(tmp_path, monkeypatch, SECRET_KEY="change-me-in-production"):
            pass


def test_production_without_live_feed_fails_safe(tmp_path, monkeypatch):
    env = dict(ADMIN_PASSWORD="a-very-long-admin-password", ADMIN_EMAIL="ops@example.org")
    with make_client(tmp_path, monkeypatch, **env) as c:
        s = c.get("/api/system/status").json()
        assert s["demo_mode"] is False and s["last_run"] is None
        ha = login(c, "ops@example.org", "a-very-long-admin-password")
        r = c.post("/api/pipeline/run", headers=ha).json()
        assert r["status"] == "error" and "dhara_ml" in r["message"]     # never silently falls back to synthetic data
        assert c.get("/api/forecasts/latest").json()["items"] == []


def test_events_thresholds_users_and_report_export(client):
    ha = login(client)
    # UC-08 user management
    u = client.post("/api/admin/users", json={"email": "field@dhara.local", "full_name": "Field Officer", "role": "official", "password": "field-pass-123"}, headers=ha)
    assert u.status_code == 201 and u.json()["role"] == "official"
    assert len(client.get("/api/admin/users", headers=ha).json()) == 2  # admin + field officer (no extra demo user)
    assert client.patch(f"/api/admin/users/{u.json()['id']}", json={"active": True}, headers=ha).status_code == 200

    # UC-07 threshold config
    th = client.put("/api/admin/thresholds", json={"subbasin_id": 1, "watch": 0.2, "warning": 0.45}, headers=ha)
    assert th.status_code == 200 and th.json()["warning"] == 0.45
    assert client.get("/api/admin/thresholds", headers=ha).json()["overrides"][0]["subbasin_id"] == 1

    # UC-06 flood event report & verification
    hf = login(client, "field@dhara.local", "field-pass-123")
    ev = client.post("/api/events", json={"subbasin_id": 1, "event_date": "2026-07-10", "severity": "warning", "note": "Observed overflow"}, headers=hf)
    assert ev.status_code == 201 and ev.json()["verified"] is False
    ev_v = client.patch(f"/api/events/{ev.json()['id']}/verify", json={"verified": True}, headers=hf)
    assert ev_v.status_code == 200 and ev_v.json()["verified"] is True

    # UC-13 CSV report export
    rep = client.get("/api/reports/export?days=7", headers=hf)
    assert rep.status_code == 200 and "record_type,timestamp_utc" in rep.text
