"""Dataset download runner. Adapters never fake success: unverified/manual sources print instructions and record status in MANIFEST.json."""
from __future__ import annotations
import hashlib, json, os
from datetime import datetime, timezone
from pathlib import Path
import requests, yaml

BBOX = [76.6, 31.4, 77.9, 32.9]   # lon_min, lat_min, lon_max, lat_max: generous box around the Beas basin above Pandoh (CHECK against your polygon)


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def fetch_http(url: str, dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / url.rsplit("/", 1)[-1]
    if out.exists():
        return out
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        tmp = out.with_suffix(out.suffix + ".part")
        with tmp.open("wb") as f:
            for c in r.iter_content(1 << 20):
                f.write(c)
        tmp.rename(out)
    return out


def fetch_zenodo(record: str, dest: Path) -> list[Path]:
    if record in ("TODO_CONFIRM", "", None):
        raise RuntimeError("Zenodo record id not set in configs/data_sources.yaml (TODO_CONFIRM)")
    meta = requests.get(f"https://zenodo.org/api/records/{record}", timeout=60)
    meta.raise_for_status()
    return [fetch_http(f["links"]["self"], dest) for f in meta.json().get("files", [])]


def fetch_earthaccess(short_name: str, dest: Path, start: str, end: str) -> list[Path]:
    import earthaccess  # pip install dhara-ml[download]
    earthaccess.login(strategy="environment")
    res = earthaccess.search_data(short_name=short_name, bounding_box=tuple(BBOX), temporal=(start, end))
    dest.mkdir(parents=True, exist_ok=True)
    return [Path(p) for p in earthaccess.download(res, str(dest))]


def fetch_cds(dataset: str, dest: Path, start: str, end: str) -> list[Path]:
    import cdsapi
    c, out = cdsapi.Client(), []
    dest.mkdir(parents=True, exist_ok=True)
    for year in range(int(start[:4]), int(end[:4]) + 1):
        f = dest / f"{dataset}_{year}.nc"
        if not f.exists():
            c.retrieve(dataset, {"variable": ["total_precipitation", "volumetric_soil_water_layer_1"], "year": str(year),
                                 "month": [f"{m:02d}" for m in range(1, 13)], "day": [f"{d:02d}" for d in range(1, 32)],
                                 "time": [f"{h:02d}:00" for h in range(24)], "area": [BBOX[3], BBOX[0], BBOX[1], BBOX[2]], "format": "netcdf"}, str(f))
        out.append(f)
    return out


def fetch_ecmwf(params: dict, dest: Path) -> list[Path]:
    from ecmwf.opendata import Client
    dest.mkdir(parents=True, exist_ok=True)
    f = dest / f"ifs_{datetime.now(timezone.utc):%Y%m%d%H}.grib2"
    Client(source="ecmwf").retrieve(target=str(f), **params)
    return [f]


def fetch_imdlib(dest: Path, start: str, end: str) -> list[Path]:
    import imdlib as imd
    dest.mkdir(parents=True, exist_ok=True)
    imd.get_data("rain", int(start[:4]), int(end[:4]), fn_format="yearwise", file_dir=str(dest))
    return list(dest.rglob("*.grd"))


def run_download(a) -> int:
    cfg = yaml.safe_load(Path(a.config).read_text())["sources"]
    if a.list or not a.keys:
        print(f"{'key':18s} {'adapter':14s} verified  purpose")
        for k, v in cfg.items():
            print(f"{k:18s} {v['adapter']:14s} {str(v.get('verified', False)):8s} {v.get('purpose','')}")
        return 0
    root = Path(a.data_dir)
    root.mkdir(parents=True, exist_ok=True)
    man_p = root / "MANIFEST.json"
    man = json.loads(man_p.read_text()) if man_p.exists() else {}
    keys = list(cfg) if a.keys == ["all"] else a.keys
    rc = 0
    for k in keys:
        s = cfg.get(k)
        if not s:
            print(f"unknown key {k}"); rc = 1; continue
        d = root / k
        if a.dry_run:
            print(f"[dry-run] {k}: {s['adapter']} -> {d}"); continue
        try:
            ad = s["adapter"]
            if ad == "manual":
                print(f"[{k}] MANUAL: {s.get('instructions') or s.get('url')}"); man[k] = {"status": "manual"}; continue
            if ad == "http":
                if s["url"].startswith("TODO"): raise RuntimeError("url is TODO_CONFIRM")
                files = [fetch_http(s["url"], d)]
            elif ad == "zenodo": files = fetch_zenodo(s["record"], d)
            elif ad == "earthaccess": files = fetch_earthaccess(s["short_name"], d, a.start, a.end)
            elif ad == "cds": files = fetch_cds(s["dataset"], d, a.start, a.end)
            elif ad == "ecmwf_opendata": files = fetch_ecmwf(s["params"], d)
            elif ad == "imdlib": files = fetch_imdlib(d, a.start, a.end)
            else: raise RuntimeError(f"unknown adapter {ad}")
            man[k] = {"status": "ok", "when": datetime.now(timezone.utc).isoformat(timespec="seconds"), "verified_url": bool(s.get("verified")),
                      "files": [{"name": f.name, "bytes": f.stat().st_size, "sha256": _sha(f)} for f in files if f.is_file()]}
            print(f"[{k}] ok ({len(files)} files)")
        except Exception as e:  # report and continue with the next dataset
            man[k] = {"status": "error", "error": str(e)}
            print(f"[{k}] FAILED: {e}"); rc = 1
    man_p.write_text(json.dumps(man, indent=2))
    return rc
