"""Feature provider bridging to `dhara_ml.live`."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

SOURCE_KEYS = ["imerg_early", "ifs_open", "smap_l4", "era5_land", "hydrobasins", "nasadem", "hiflo_dat"]
IST = timezone(timedelta(hours=5, minutes=30))


class NoLiveFeed(RuntimeError):
    pass


class LiveProvider:
    """Calls dhara_ml.live.fetch_live_features (optional dependency). Never falls back to synthetic data."""

    def get(self, subbasins: list[dict], issued_at: datetime) -> dict:
        try:
            from dhara_ml.live import fetch_live_features  # type: ignore
        except ImportError as e:
            raise NoLiveFeed("dhara_ml is not installed in this environment (pip install -e ml[all]); live feeds unavailable") from e
        geo = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": sb["geometry"], "properties": {**sb["props"], "id": sb["id"]}} for sb in subbasins]}
        try:
            res = fetch_live_features(geo, issued_at)
        except (NotImplementedError, RuntimeError) as e:
            raise NoLiveFeed(str(e)) from e
        if "features" not in res:  # tolerate the plain {id: feats} form
            res = {"features": res, "sources": {}}
        return res


def get_provider() -> LiveProvider:
    return LiveProvider()
