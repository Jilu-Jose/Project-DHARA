"""Pre-registered stop rule (paper Sec. VII-C): continue only if A0 beats B1 and B2 in CSI and BSS with non-overlapping 95% CIs."""
from __future__ import annotations


def _beats(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """a's lower bound above b's upper bound."""
    return a[0] > b[1]


def stop_rule(ci: dict) -> dict:
    """ci: {model: {"csi": (lo,hi), "bss": (lo,hi)}}. Returns {"passed": bool, "detail": str}."""
    try:
        a = ci["A0"]
        checks = {f"{m}/{s}": _beats(a[s], ci[m][s]) for m in ("B1", "B2") for s in ("csi", "bss")}
    except KeyError as e:
        return {"passed": None, "detail": f"missing results for {e}; cannot evaluate the stop rule"}
    failed = [k for k, v in checks.items() if not v]
    if not failed:
        return {"passed": True, "detail": "A0 beats B1 and B2 in CSI and BSS with non-overlapping 95% intervals."}
    return {"passed": False, "detail": "Not met for: " + ", ".join(failed) + ". Report the negative result; do not claim the hydrological stage adds value."}
