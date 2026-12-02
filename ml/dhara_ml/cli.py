"""dhara-ml command line: download | stage1 | train | validate-bundle."""
from __future__ import annotations
import argparse, json, logging, sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser("dhara-ml", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("download", help="download datasets listed in configs/data_sources.yaml")
    d.add_argument("keys", nargs="*", help="dataset keys (default: list them)")
    d.add_argument("--config", default="configs/data_sources.yaml"); d.add_argument("--data-dir", default="data/raw")
    d.add_argument("--list", action="store_true"); d.add_argument("--dry-run", action="store_true")
    d.add_argument("--start", default="2001-01-01"); d.add_argument("--end", default="2025-12-31")
    t = sub.add_parser("train", help="train Stage 2/3 + baselines + ablations from a feature table (parquet/csv) and export the bundle")
    t.add_argument("--features", required=True); t.add_argument("--out", default="models/current"); t.add_argument("--boot", type=int, default=100)
    t.add_argument("--mode", choices=["full", "rainfall_only"], default="full", help="full (with Stage-1 runoff_pct) or rainfall_only")
    t.add_argument("--splits", default="2001-2014,2015-2018,2019-2025", help="train,val,test year ranges")
    t.add_argument("--seeds", default="0", help="comma-separated random seeds (e.g. 0,1,2,3,4)")
    s1 = sub.add_parser("stage1", help="write NeuralHydrology config (and optionally run training)")
    s1.add_argument("--data-dir", default="data/processed/stage1"); s1.add_argument("--out", default="runs/stage1_config.yml"); s1.add_argument("--run", action="store_true")
    v = sub.add_parser("validate-bundle"); v.add_argument("path")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if a.cmd == "download":
        from .download.cli import run_download
        return run_download(a)
    if a.cmd == "train":
        import pandas as pd
        from .train.train_all import run
        p = Path(a.features)
        df = pd.read_parquet(p) if p.suffix == ".parquet" else pd.read_csv(p, parse_dates=["date"])
        df["date"] = pd.to_datetime(df["date"])
        years = tuple(tuple(int(y) for y in part.split("-")) for part in a.splits.split(","))
        seeds = tuple(int(s.strip()) for s in a.seeds.split(",") if s.strip())
        r = run(df, Path(a.out), n_boot=a.boot, mode=a.mode, years=years, seeds=seeds)
        from .evaluate.plots import make_plots
        make_plots(r["metrics"], Path(a.out) / "figures")
        print("exported to", a.out); return 0
    if a.cmd == "stage1":
        from .train.stage1 import write_config, run_training
        cfg = write_config(Path(a.data_dir), Path(a.out)); print("wrote", cfg)
        if a.run: run_training(cfg)
        return 0
    if a.cmd == "validate-bundle":
        from .export import validate_bundle
        errs = validate_bundle(json.loads(Path(a.path).read_text()))
        print("valid" if not errs else "\n".join(errs)); return 1 if errs else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
