"""Feature provider bridging to `dhara_ml.live`."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import math, random

SOURCE_KEYS = ["imerg_early", "ifs_open", "smap_l4", "era5_land", "hydrobasins", "nasadem", "hiflo_dat"]
IST = timezone(timedelta(hours=5, minutes=30))


class NoLiveFeed(RuntimeError):
    pass


class DemoProvider:
    """Returns synthetic features so the full pipeline path runs without credentials."""

    _ELEVATED = {5, 7, 12, 19, 3, 9, 23, 31}

    def get(self, subbasins: list[dict], issued_at: datetime) -> dict:
        rng = random.Random(int(issued_at.timestamp()) & 0xFFFF)
        features: dict[int, dict] = {}
        base_day = issued_at.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        for sb in subbasins:
            sid = int(sb["id"])
            elevated = sid in self._ELEVATED
            r24 = max(0.0, 18.0 + 6.0 * math.sin(math.pi * sid / 20) +
                      12.0 * math.sin(2 * math.pi * sid / 7) + rng.gauss(0, 4))
            if elevated:
                r24 *= 1.6
            r72 = r24 * 2.6 + rng.uniform(0, 8)
            api = r24 * 0.85 + rng.uniform(5, 30)
            fc_h1 = max(0.0, r24 * rng.uniform(0.6, 1.4))
            fc_h2 = max(0.0, fc_h1 * rng.uniform(0.5, 1.3))
            rain_pct = min(1.0, (r24 / 110.0) * (1.6 if elevated else 1.0))
            soil = min(100.0, 32.0 + 0.55 * api)
            runoff_pct = min(1.0, ((api / 180.0) ** 1.6) * (1.8 if elevated else 1.0))
            slope = 20.0 + (sid % 15)
            rain_series = []
            for d in range(-3, 0):
                for h in range(0, 24, 6):
                    t = base_day + timedelta(days=d, hours=h + 6)
                    rain_series.append({"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": "observed",
                                        "mm": round(max(0.0, r24 / 4 + rng.gauss(0, 1)), 2)})
            for d, h_step in [(0, 6), (0, 12), (0, 18), (1, 6)]:
                t = base_day + timedelta(days=d, hours=h_step)
                rain_series.append({"t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": "forecast",
                                    "mm": round(max(0.0, fc_h1 / 4 + rng.gauss(0, 2)), 2)})
            features[sid] = {
                "rain_24h_mm": round(r24, 1), "rain_72h_mm": round(r72, 1),
                "api_mm": round(api, 1), "rain_pct": round(rain_pct, 3),
                "forecast_rain_mm_h1": round(fc_h1, 1), "forecast_rain_mm_h2": round(fc_h2, 1),
                "soil_moisture_pct": round(soil, 1), "runoff_pct": round(runoff_pct, 3),
                "slope_deg": round(slope, 1), "completeness": 1.0 if elevated else 0.9,
                "rain_series": rain_series,
            }
        sources = {k: {"status": "demo", "detail": "Synthetic — DEMO_MODE"} for k in SOURCE_KEYS}
        sources.update({
            "era5_land": {"status": "ok", "detail": "Training only"},
            "hydrobasins": {"status": "ok", "detail": f"{len(subbasins)} sub-basin polygons loaded"},
            "nasadem": {"status": "ok", "detail": "Static terrain attributes loaded"},
            "hiflo_dat": {"status": "ok", "detail": "Historical event inventory frozen"},
        })
        return {"features": features, "sources": sources}


class LiveProvider:
    """Calls dhara_ml.live.fetch_live_features. Never falls back to synthetic data."""

    def get(self, subbasins: list[dict], issued_at: datetime) -> dict:
        try:
            from dhara_ml.live import fetch_live_features  # type: ignore
        except ImportError as e:
            raise NoLiveFeed("dhara_ml not installed; live feeds unavailable") from e
        geo = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": sb["geometry"],
             "properties": {**sb["props"], "id": sb["id"]}} for sb in subbasins]}
        try:
            res = fetch_live_features(geo, issued_at)
        except (NotImplementedError, RuntimeError) as e:
            raise NoLiveFeed(str(e)) from e
        if "features" not in res:
            res = {"features": res, "sources": {}}
        return res


def get_provider(demo_mode: bool = False):
    return DemoProvider() if demo_mode else LiveProvider()
