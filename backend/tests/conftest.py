import json
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

TEST_ADMIN_EMAIL = "admin@dhara.local"
TEST_ADMIN_PASSWORD = "test-admin-password-123"

TEST_GEOJSON = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[77.1, 32.2], [77.2, 32.2], [77.2, 32.3], [77.1, 32.3], [77.1, 32.2]]]},
            "properties": {
                "id": 1, "name": "Upper Beas (Manali)", "name_hi": "ऊपरी ब्यास (मनाली)",
                "tributary": "Beas", "district": "Kullu", "area_km2": 255.3,
                "elev_min_m": 1003, "elev_max_m": 5616, "mean_slope_deg": 37.5, "centroid": [77.15, 32.25],
            },
        },
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [[[77.2, 32.2], [77.3, 32.2], [77.3, 32.3], [77.2, 32.3], [77.2, 32.2]]]},
            "properties": {
                "id": 2, "name": "Solang-Rohtang", "name_hi": "सोलंग-रोहतांग",
                "tributary": "Solang", "district": "Kullu", "area_km2": 329.5,
                "elev_min_m": 963, "elev_max_m": 5823, "mean_slope_deg": 41.3, "centroid": [77.25, 32.25],
            },
        },
    ],
}


def make_client(tmp_path, monkeypatch, **env):
    gj = tmp_path / "subbasins.geojson"
    if not gj.exists():
        gj.write_text(json.dumps(TEST_GEOJSON), encoding="utf-8")
    base = {
        "DATABASE_URL": f"sqlite:///{tmp_path}/t.db",
        "SCHEDULER_ENABLED": "false",
        "MODEL_DIR": str(tmp_path / "models"),
        "GEOJSON_PATH": str(gj),
        "SECRET_KEY": "test-secret-test-secret-test-secret-123",
        "ADMIN_EMAIL": TEST_ADMIN_EMAIL,
        "ADMIN_PASSWORD": TEST_ADMIN_PASSWORD,
        "DEMO_MODE": "false",   # tests always run in production mode
    }
    base.update(env)
    for k, v in base.items():
        monkeypatch.setenv(k, v)
    from app import config, db, pipeline
    config.get_settings.cache_clear()
    pipeline._bundle_cache.update(mtime=None, bundle=None)
    db._engine = None
    from app.main import create_app
    return TestClient(create_app())


def fake_live_features(subbasins: list[dict], issued_at: datetime) -> dict:
    base_day = issued_at.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    series = [
        {"t": (base_day + timedelta(hours=6 * j)).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": "observed" if j < 16 else "forecast", "mm": 5.0}
        for j in range(24)
    ]
    feats = {}
    for sb in subbasins:
        heavy = sb["id"] == 1
        feats[sb["id"]] = {
            "rain_24h_mm": 110.0 if heavy else 10.0,
            "rain_72h_mm": 160.0 if heavy else 20.0,
            "api_mm": 80.0 if heavy else 15.0,
            "rain_pct": 0.96 if heavy else 0.25,
            "soil_moisture_pct": 82.0 if heavy else 40.0,
            "runoff_pct": 0.91 if heavy else 0.20,
            "slope_deg": float(sb["props"].get("mean_slope_deg", 25.0)),
            "forecast_rain_mm_h1": 95.0 if heavy else 8.0,
            "forecast_rain_mm_h2": 50.0 if heavy else 5.0,
            "completeness": 1.0,
            "rain_series": series,
        }
    return {"features": feats, "sources": {"imerg_early": {"status": "ok", "detail": "test fixture"}}}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.providers import LiveProvider
    monkeypatch.setattr(LiveProvider, "get", lambda self, sbs, issued_at: fake_live_features(sbs, issued_at))
    with make_client(tmp_path, monkeypatch) as c:
        from app import db as dbm
        from app.config import get_settings
        from app.pipeline import compute
        s = get_settings()
        base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        with dbm.session_factory()() as db:
            for k in range(3, 0, -1):
                compute(db, s, base - timedelta(days=k), create_alerts=False, actor="system")
            compute(db, s, base, create_alerts=True, actor="system")
        yield c


def login(client, email=TEST_ADMIN_EMAIL, pw=TEST_ADMIN_PASSWORD):
    r = client.post("/api/auth/login", data={"username": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


BUNDLE = {
    "schema": 1, "name": "dhara-stage3", "version": "t-1", "trained_at": "2026-01-01T00:00:00Z", "mode": "rainfall_only",
    "thresholds": {"watch": 0.25, "warning": 0.5},
    "heads": {str(h): {"features": ["rain_24h_mm", "forecast_rain_mm", "api_mm"], "mean": [20, 20, 40], "std": [20, 20, 40],
                       "intercept": -2.0, "coef": [0.8, 1.2, 0.5], "isotonic": {"x": [0, 1], "y": [0, 1]},
                       "bootstrap": [{"intercept": -2.1, "coef": [0.7, 1.1, 0.4]}, {"intercept": -1.9, "coef": [0.9, 1.3, 0.6]}]} for h in (1, 2)},
    "runoff_reference": {},
}


@pytest.fixture
def bundle_dir(tmp_path):
    d = tmp_path / "models"
    d.mkdir()
    (d / "model_bundle.json").write_text(json.dumps(BUNDLE))
    return d
