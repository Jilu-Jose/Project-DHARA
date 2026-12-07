import json
import numpy as np, pandas as pd, pytest
from dhara_ml.train import cmal
from dhara_ml.preprocess.bias_correction import QuantileMapper, scale_subdaily, relative_bias
from dhara_ml.preprocess.features import api, Percentiler, Standardizer, zonal_mean_numpy
from dhara_ml.preprocess.labels import daily_labels, cohens_kappa, shift_label
from dhara_ml.train.stage2 import RunoffReference
from dhara_ml.train.stage3 import fit_head, predict, cost_loss_threshold
from dhara_ml.evaluate import metrics as M
from dhara_ml.evaluate.stop_rule import stop_rule
from dhara_ml.export import build_bundle, validate_bundle


def test_cmal_cdf_ppf_roundtrip_and_pdf_integrates():
    mu, lam, tau = 2.0, 1.5, 0.3
    u = np.array([0.05, 0.3, 0.7, 0.95])
    assert np.allclose(cmal.al_cdf(cmal.al_ppf(u, mu, lam, tau), mu, lam, tau), u)
    x = np.linspace(-60, 60, 200001)
    assert abs(np.trapezoid(cmal.al_pdf(x, mu, lam, tau), x) - 1) < 1e-3
    pi = np.array([[0.6, 0.4]]); m = np.array([[1.0, 5.0]]); l = np.array([[1.0, 2.0]]); t = np.array([[0.5, 0.8]])
    s = cmal.sample_mixture(pi, m, l, t, n=20000)
    assert s.min() >= 0 and abs(np.mean(s <= 3.0) - cmal.mixture_cdf(np.array([3.0]), pi, m, l, t)[0]) < 0.03


def test_quantile_mapping_reduces_bias_and_is_monotone():
    rng = np.random.default_rng(0)
    ref = rng.gamma(1, 10, 3000); sat = ref * 1.4
    df = pd.DataFrame({"date": pd.date_range("2001-01-01", periods=3000), "subbasin_id": 1, "sat": sat, "ref": ref})
    qm = QuantileMapper().fit(df)
    out = qm.apply(df)
    assert abs(relative_bias(out, ref)) < abs(relative_bias(sat, ref)) / 5
    srt = np.sort(sat)
    assert np.all(np.diff(qm.apply_one(srt[:300], 1, 1)) >= -1e-9)


def test_halfhourly_scaling_conserves_daily_total():
    r = np.random.default_rng(1).gamma(1, 2, 48)
    assert scale_subdaily(r, r.sum(), 37.0).sum() == pytest.approx(37.0)
    z = np.zeros(48); assert scale_subdaily(z, 0.0, 5.0).sum() == 0


def test_api_recursion_and_percentile_and_zonal():
    a = api(pd.Series([10.0, 0, 0]), rho=0.5)
    assert list(a) == [10.0, 5.0, 2.5]
    p = Percentiler().fit(pd.Series(np.arange(100.0)), pd.Series([1] * 100))
    assert p.transform_one(49.5, 1) == pytest.approx(0.5)
    assert zonal_mean_numpy([10, 20], [1, 3]) == pytest.approx(17.5)


def test_runoff_reference_percentile_and_bundle_quantiles():
    ref = RunoffReference().fit({1: np.arange(1000.0)})
    assert ref.percentile(1, 499.5) == pytest.approx(0.5)
    q = ref.to_bundle()["1"]; assert len(q) == 101 and q == sorted(q)


def test_labels_and_kappa():
    ev = pd.DataFrame({"subbasin_id": [1, 1], "date": ["2020-07-01", "2020-07-01"]})
    g = daily_labels(ev, [1, 2], pd.date_range("2020-06-30", "2020-07-02"))
    assert g["y"].sum() == 1 and len(g) == 6
    assert shift_label(g, 1)[0] == 1           # day 06-30 issues a forecast for 07-01
    assert cohens_kappa([1, 0, 1, 0], [1, 0, 1, 0]) == 1.0
    assert cohens_kappa([1, 1, 0, 0], [1, 0, 1, 0]) == pytest.approx(0.0)


def _data(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 3)); y = (rng.random(n) < 1 / (1 + np.exp(-(X @ [1.5, 1.0, 0.0] - 3)))).astype(int)
    return X, y


def test_stage3_bundle_roundtrip_matches_sklearn_free_numpy_inference():
    X, y = _data(6000)
    h = fit_head(X[:3000], y[:3000], X[3000:], y[3000:], ["runoff_pct", "rain_pct", "api_mm"], n_boot=20)
    b = build_bundle({1: h}, {"watch": 0.25, "warning": 0.5}, {"1": list(np.linspace(0, 1, 101))}, mode="full")
    assert validate_bundle(json.loads(json.dumps(b))) == []
    b2 = json.loads(json.dumps(b))
    p, lo, hi = predict(b2["heads"]["1"], X[3000:3100], with_interval=True)
    assert np.allclose(p, predict(h, X[3000:3100])) and np.all(lo <= p + 1e-12) and np.all(hi >= p - 1e-12)
    assert 0 <= p.min() and p.max() <= 1
    assert cost_loss_threshold(1, 4) == 0.25


def test_calibration_is_reasonable():
    X, y = _data(20000, 1)
    h = fit_head(X[:10000], y[:10000], X[10000:15000], y[10000:15000], ["a", "b", "c"], n_boot=0)
    p = predict(h, X[15000:]); assert M.ece(p, y[15000:]) < 0.03


def test_no_leakage_scaler_uses_train_only():
    X, y = _data(2000)
    Xv = X.copy() + 100                      # shifted validation must not change the fitted scaler
    h = fit_head(X, y, Xv, y, ["a", "b", "c"], n_boot=0)
    assert np.allclose(h.mean, X.mean(0)) and np.allclose(Standardizer().fit(X).mean, X.mean(0))


def test_feasibility_rule_restricts_predictors():
    rng = np.random.default_rng(0); X = rng.normal(size=(500, 6)); y = np.zeros(500, int); y[:20] = 1
    X[:20, 0] += 3
    h = fit_head(X, y, X, y, list("abcdef"), n_boot=0)
    assert len(h.features) == 2 and "a" in h.features      # 20 positives -> at most 2 predictors


def test_metrics_and_stop_rule():
    y = np.array([1, 1, 0, 0, 0, 1]); p = np.array([.9, .4, .6, .1, .2, .8])
    s = M.scores(p, y, 0.5); assert s["pod"] == pytest.approx(2 / 3) and s["far"] == pytest.approx(1 / 3) and s["csi"] == pytest.approx(0.5)
    assert M.bss(y.astype(float), y) == pytest.approx(1.0)
    assert M.nse([1, 2, 3], [1, 2, 3]) == 1.0 and M.kge([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    ok = {"A0": {"csi": (.5, .6), "bss": (.3, .4)}, "B1": {"csi": (.1, .2), "bss": (-.3, -.2)}, "B2": {"csi": (.2, .3), "bss": (.1, .2)}}
    assert stop_rule(ok)["passed"] is True
    ok["B2"]["csi"] = (.2, .55); assert stop_rule(ok)["passed"] is False


def test_validate_bundle_rejects_bad_inputs():
    X, y = _data(2000); h = fit_head(X, y, X, y, ["a", "b", "c"], n_boot=0)
    b = build_bundle({1: h}, {"watch": 0.25, "warning": 0.5}, {"1": list(np.linspace(0, 1, 101))})
    assert any("unknown features" in e for e in validate_bundle(b))


def test_end_to_end_train_and_export(tmp_path):
    from dhara_ml.train.train_all import run
    rng = np.random.default_rng(0)
    dates = pd.date_range("2001-01-01", "2025-12-31", freq="D")
    rows = []
    for sb in range(1, 5):
        n = len(dates)
        rain = rng.gamma(1.0, 8.0, n)
        df_sb = pd.DataFrame({
            "date": dates,
            "subbasin_id": sb,
            "rain_24h_mm": rain,
            "rain_72h_mm": pd.Series(rain).rolling(3, min_periods=1).sum().to_numpy(),
            "api_mm": rain * 1.5,
            "rain_pct": np.clip(rain / 50.0, 0, 1),
            "slope_deg": 25.0 + sb,
            "soil_moisture_pct": np.clip(30.0 + rain, 0, 100),
            "_runoff_h1": 0.3 * rain,
            "forecast_rain_mm_h1": rain,
            "runoff_pct_h1": np.clip(rain / 50.0, 0, 1),
            "y_h1": (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 3.5)))).astype(float),
            "forecast_rain_mm_h2": rain,
            "runoff_pct_h2": np.clip(rain / 50.0, 0, 1),
            "y_h2": (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 3.5)))).astype(float),
        })
        rows.append(df_sb)
    r = run(pd.concat(rows, ignore_index=True), tmp_path, n_boot=10, eval_boot=20)
    assert (tmp_path / "model_bundle.json").exists() and (tmp_path / "metrics.json").exists()
    m = json.loads((tmp_path / "metrics.json").read_text())
    assert m["available"] and {x["id"] for x in m["events"]["models"]} >= {"A0", "B1", "B2"}
    assert validate_bundle(json.loads((tmp_path / "model_bundle.json").read_text())) == []


def test_rainfall_only_train_and_export(tmp_path):
    from dhara_ml.train.train_all import run
    rng = np.random.default_rng(1)
    dates = pd.date_range("2010-01-01", "2023-12-31", freq="D")
    rows = []
    for sb in range(1, 4):
        n = len(dates)
        rain = rng.gamma(1.0, 9.0, n)
        rows.append(pd.DataFrame({
            "date": dates,
            "subbasin_id": sb,
            "rain_24h_mm": rain,
            "rain_72h_mm": pd.Series(rain).rolling(3, min_periods=1).sum().to_numpy(),
            "api_mm": rain * 1.4,
            "rain_pct": np.clip(rain / 50.0, 0, 1),
            "slope_deg": 24.0 + sb,
            "forecast_rain_mm_h1": rain,
            "y_h1": (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 3.2)))).astype(float),
            "forecast_rain_mm_h2": rain,
            "y_h2": (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 3.2)))).astype(float),
        }))
    r = run(pd.concat(rows, ignore_index=True), tmp_path, n_boot=10, eval_boot=20,
            mode="rainfall_only", years=((2010, 2017), (2018, 2020), (2021, 2023)))
    b = json.loads((tmp_path / "model_bundle.json").read_text())
    assert b["mode"] == "rainfall_only" and b["runoff_reference"] == {}
    assert validate_bundle(b) == []


def test_sparse_events_feasibility_and_thresholds(tmp_path):
    from dhara_ml.train.train_all import run
    rng = np.random.default_rng(7)
    dates = pd.date_range("2010-01-01", "2020-12-31", freq="D")
    rows = []
    for sb in range(1, 5):
        n = len(dates)
        rain = rng.gamma(1.0, 5.0, n)
        y1 = np.zeros(n)
        y2 = np.zeros(n)
        if sb == 1:
            y1[[100, 500, 1000, 1500, 2000, 2500, 2950, 3100, 3300, 3700]] = 1.0
            y2[[101, 501, 1001, 1501, 2001, 2501, 2951, 3101, 3301, 3701]] = 1.0
            rain[[100, 500, 1000, 1500, 2000, 2500, 2950, 3100, 3300, 3700]] += 80.0
        rows.append(pd.DataFrame({
            "date": dates, "subbasin_id": sb, "rain_24h_mm": rain,
            "rain_72h_mm": pd.Series(rain).rolling(3, min_periods=1).sum().to_numpy(),
            "api_mm": rain * 1.3, "rain_pct": np.clip(rain / 100.0, 0, 1), "slope_deg": 25.0,
            "forecast_rain_mm_h1": rain, "y_h1": y1, "forecast_rain_mm_h2": rain, "y_h2": y2,
        }))
    run(pd.concat(rows, ignore_index=True), tmp_path, n_boot=5, eval_boot=10,
        mode="rainfall_only", years=((2010, 2016), (2017, 2018), (2019, 2020)))
    b = json.loads((tmp_path / "model_bundle.json").read_text())
    assert len(b["heads"]["1"]["features"]) == 1
    assert validate_bundle(b) == []


def test_multiseed_a5_and_paper_subsets(tmp_path):
    from dhara_ml.train.train_all import run
    rng = np.random.default_rng(11)
    dates = pd.date_range("2018-01-01", "2023-12-31", freq="D")
    rows = []
    for sb in range(1, 3):
        n = len(dates)
        rain = rng.gamma(1.0, 10.0, n)
        y1 = (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 2.6)))).astype(float)
        y2 = (rng.random(n) < 1 / (1 + np.exp(-(0.05 * rain - 2.6)))).astype(float)
        july23 = (dates.year == 2023) & (dates.month == 7)
        if sb == 1 and july23.any():
            y1[np.where(july23)[0][0]] = 1.0
        rows.append(pd.DataFrame({
            "date": dates, "subbasin_id": sb, "rain_24h_mm": rain,
            "rain_72h_mm": pd.Series(rain).rolling(3, min_periods=1).sum().to_numpy(),
            "api_mm": rain * 1.2, "rain_pct": np.clip(rain / 60.0, 0, 1),
            "raw_rain_24h_mm": rain * 1.3, "raw_rain_pct": np.clip(rain / 60.0, 0, 1),
            "slope_deg": 20.0 + sb * 5.0, "elev_mean_m": 1800.0 if sb == 1 else 3600.0,
            "snow_cover_pct": np.clip(50.0 - rain, 0, 100),
            "soil_moisture_pct": np.clip(25.0 + rain, 0, 100), "_runoff_h1": 0.4 * rain,
            "runoff_pct_h1": np.clip(rain / 60.0, 0, 1), "forecast_rain_mm_h1": rain, "y_h1": y1,
            "runoff_pct_h2": np.clip(rain / 60.0, 0, 1), "forecast_rain_mm_h2": rain, "y_h2": y2,
        }))
    r = run(pd.concat(rows, ignore_index=True), tmp_path, n_boot=5, eval_boot=10,
            seeds=(0, 1, 2), years=((2018, 2020), (2021, 2021), (2022, 2023)),
            bias_metrics={"raw_rb": 0.3, "corrected_rb": 0.02})
    m = r["metrics"]
    assert {"A1", "A2", "A3", "A4", "A5"} <= {a["run"] for a in m["ablation"]}
    sub_names = {s["name"] for s in m["subsets"]}
    assert {"July 2023", "Excluding 2023", "Elevation < 2000 m"} & sub_names
    assert m["bias_correction"]["corrected_rb"] == 0.02


def test_live_fetch_fails_when_no_feeds_and_succeeds_with_mocked_sources(monkeypatch):
    from datetime import datetime, timezone
    from dhara_ml.live import fetch as lf
    geo = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[77.1, 32.2], [77.2, 32.2], [77.2, 32.3], [77.1, 32.3], [77.1, 32.2]]]},
         "properties": {"id": 1, "mean_slope_deg": 31.0, "centroid": [77.15, 32.25]}}
    ]}
    monkeypatch.delenv("EARTHDATA_USERNAME", raising=False)
    monkeypatch.delenv("EARTHDATA_PASSWORD", raising=False)
    monkeypatch.setattr(lf, "_forecast_ifs", lambda *a, **k: ({}, {"status": "error", "detail": "offline"}))
    with pytest.raises(RuntimeError, match="dhara_ml.live"):
        lf.fetch_live_features(geo, datetime(2025, 7, 10, 0, 0, tzinfo=timezone.utc))

    idx = pd.date_range("2025-07-01", "2025-07-10", freq="6h", tz=timezone.utc)
    monkeypatch.setattr(lf, "_observed_imerg", lambda *a, **k: ({1: pd.Series(5.0, index=idx)}, {"status": "ok", "detail": "ok"}))
    monkeypatch.setattr(lf, "_forecast_ifs", lambda *a, **k: ({1: (40.0, 20.0)}, {"status": "ok", "detail": "ok"}))
    monkeypatch.setattr(lf, "_soil_smap", lambda *a, **k: ({1: 62.0}, {"status": "ok", "detail": "ok"}))
    res = lf.fetch_live_features(geo, datetime(2025, 7, 10, 0, 0, tzinfo=timezone.utc))
    f1 = res["features"][1]
    assert f1["rain_24h_mm"] > 0 and f1["forecast_rain_mm_h1"] == 40.0 and f1["soil_moisture_pct"] == 62.0
    assert f1["completeness"] == 1.0 and len(f1["rain_series"]) == 20


def test_imerg_granule_date_and_dbf_parser(tmp_path):
    import struct
    from dhara_ml.preprocess.imerg import _granule_date
    dt = _granule_date({"meta": {"native-id": "3B-DAY-E.MS.MRG.3IMERG.20230709-S000000-E235959.V07B.nc4"}}, "")
    assert dt == pd.Timestamp("2023-07-09")
    dt2 = _granule_date({}, "https://host/3B-DAY-E.MS.MRG.3IMERG.20180923-S000000-E235959.V07B.nc4")
    assert dt2 == pd.Timestamp("2018-09-23")

    # Minimal dBASE III file with 2 records (one target match, one skipped) to verify Cell 4 parser
    hdr = struct.pack("<4sIHH20s", b"\x03\x18\x01\x01", 2, 32 + 64 + 1, 1 + 12 + 8, b"\x00" * 20)
    f1 = b"HYBAS_ID\x00\x00\x00N" + b"\x00" * 4 + bytes([12, 0]) + b"\x00" * 14
    f2 = b"ELEV\x00\x00\x00\x00\x00\x00\x00F" + b"\x00" * 4 + bytes([8, 2]) + b"\x00" * 14
    r1 = b" " + f"{4120001234:>12}".encode() + f"{2450.50:>8}".encode()
    r2 = b" " + f"{9999999999:>12}".encode() + f"{100.00:>8}".encode()
    dbf = tmp_path / "t.dbf"
    dbf.write_bytes(hdr + f1 + f2 + b"\r" + r1 + r2)
    nb = json.loads((pd.io.common.get_handle if False else __import__("pathlib").Path(__file__).resolve().parents[1] / "notebooks" / "train_stage1_colab_fixed.ipynb").read_text(encoding="utf-8"))
    ns = {"np": np, "pd": pd}
    exec("import struct\n" + "".join(next(c for c in nb["cells"] if c.get("id") == "1ea7eac2")["source"]).split("\nif not STEPS.done")[0].split("def _stream_dbf_by_id")[1].replace("(dbf_path", "def _stream_dbf_by_id(dbf_path", 1), ns)
    out = ns["_stream_dbf_by_id"](dbf, "HYBAS_ID", {4120001234})
    assert list(out["HYBAS_ID"]) == [4120001234] and float(out["ELEV"].iloc[0]) == pytest.approx(2450.5)
