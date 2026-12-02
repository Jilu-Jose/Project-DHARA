"""Baseline B1 / fallback: IMD 24 h rainfall categories -> nominal score (NOT a calibrated probability)."""
import numpy as np

# rainfall (mm/24h) -> nominal score. Anchors sit on the IMD category edges: heavy >=64.5, very heavy >=115.6, extremely heavy >=204.5
_R = [0.0, 64.5, 115.6, 204.5, 300.0]
_P = [0.02, 0.25, 0.50, 0.80, 0.95]


def rule_score(rain_24h_mm: float, forecast_rain_mm: float) -> float:
    """Highest of observed last-24h and forecast target-day rainfall, mapped through the IMD categories."""
    return float(np.interp(max(rain_24h_mm, forecast_rain_mm), _R, _P))
