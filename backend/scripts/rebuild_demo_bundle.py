"""Rebuild the demo bundle calibrated to the demo provider's exact feature ranges."""
import math, random, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[2] / "ml"))

from dhara_ml.train.stage3 import fit_head, predict, thresholds_from_validation
from dhara_ml.evaluate.metrics import scores, bss
from dhara_ml.export import build_bundle, validate_bundle, write_bundle

ELEVATED = {5, 7, 12, 19, 3, 9, 23, 31}
OUT = Path(__file__).parents[2] / "models" / "current"


def demo_feats(sid: int, day: int, rng: random.Random) -> dict:
    r24 = max(0.0, 18.0 + 6.0 * math.sin(math.pi * sid / 20)
              + 12.0 * math.sin(2 * math.pi * (day + sid) / 7)
              + rng.gauss(0, 4))
    if sid in ELEVATED:
        r24 *= 1.6
    api = r24 * 0.85 + rng.uniform(5, 30)
    fc1 = max(0.0, r24 * rng.uniform(0.6, 1.4))
    rp = min(1.0, (r24 / 110.0) * (1.6 if sid in ELEVATED else 1.0))
    soil = min(100.0, 32.0 + 0.55 * api)
    rof = min(1.0, (api / 180.0) ** 1.6 * (1.8 if sid in ELEVATED else 1.0))
    slp = 20.0 + (sid % 15)
    return dict(runoff_pct=rof, rain_pct=rp, api_mm=api,
                forecast_rain_mm=fc1, slope_deg=slp, soil_moisture_pct=soil)


FEATS = ["runoff_pct", "rain_pct", "api_mm", "forecast_rain_mm", "slope_deg", "soil_moisture_pct"]


def main() -> None:
    rng = random.Random(2024_07_15)
    rng_y = random.Random(99)

    rows, ys = [], []
    for d in range(-1095, 0):
        for sid in range(1, 40):
            f = demo_feats(sid, d, rng)
            if sid in ELEVATED and f["runoff_pct"] > 0.5:
                p_ev = 0.30
            elif sid in ELEVATED:
                p_ev = 0.08
            elif f["runoff_pct"] > 0.60:
                p_ev = 0.12
            elif f["rain_pct"] > 0.80:
                p_ev = 0.05
            else:
                p_ev = 0.005
            rows.append([f[k] for k in FEATS])
            ys.append(1 if rng_y.random() < p_ev else 0)

    X, y = np.array(rows), np.array(ys)
    n = len(X)
    tr_e, va_e, te_e = int(0.6 * n), int(0.8 * n), n
    Xtr, ytr = X[:tr_e], y[:tr_e]
    Xva, yva = X[tr_e:va_e], y[tr_e:va_e]
    Xte, yte = X[va_e:], y[va_e:]
    print(f"train={len(Xtr):,}  val={len(Xva):,}  test={len(Xte):,}  "
          f"event_rate={y.mean():.3f}  positives={y.sum():,}")

    head = fit_head(Xtr, ytr, Xva, yva, FEATS, n_boot=50, seed=0)
    pva = predict(head, Xva)
    thr = thresholds_from_validation(pva, yva)
    pte = predict(head, Xte)

    s = scores(pte, yte, thr["warning"])
    b = bss(pte, yte)
    print(f"test: POD={s['pod']:.3f}  FAR={s['far']:.3f}  CSI={s['csi']:.3f}  BSS={b:.3f}")
    print(f"thresholds: watch={thr['watch']:.4f}  warning={thr['warning']:.4f}")

    el_mask = X[va_e:, 0] > 0.6
    if el_mask.any():
        print(f"elevated test rows: n={el_mask.sum()}  "
              f"mean_p={pte[el_mask].mean():.3f}  max_p={pte[el_mask].max():.3f}")

    # runoff reference per sub-basin from first 1.5 yr of train
    rng2 = random.Random(2024_07_15)
    ref: dict[str, list[float]] = {}
    for sid in range(1, 40):
        vals = [demo_feats(sid, d, rng2)["runoff_pct"] for d in range(-1095, -547)]
        ref[str(sid)] = np.quantile(vals, np.linspace(0, 1, 101)).tolist()

    bundle = build_bundle({1: head, 2: head}, thr, ref, None, "full", "DEMO-1")
    errs = validate_bundle(bundle)
    assert not errs, errs
    write_bundle(bundle, OUT)
    print("Demo bundle written to", OUT)


if __name__ == "__main__":
    main()
