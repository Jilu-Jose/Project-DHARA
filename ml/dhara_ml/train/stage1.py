"""Stage 1: NeuralHydrology hindcast-forecast LSTM with a CMAL head (paper Sec. V-B).

The YAML keys below follow NeuralHydrology's documented config (model: handoff_forecast_lstm, head: cmal) but were NOT
run in the build sandbox (no GPU/torch, no data). Check them against your installed neuralhydrology version.
"""
from __future__ import annotations
from pathlib import Path
import yaml

CONFIG = {
    "experiment_name": "dhara_stage1", "run_dir": "runs",
    "train_basin_file": "data/processed/stage1/basins_train.txt",
    "validation_basin_file": "data/processed/stage1/basins_val.txt",
    "test_basin_file": "data/processed/stage1/basins_test.txt",
    "train_start_date": "01/01/1990", "train_end_date": "31/12/2010",
    "validation_start_date": "01/01/2011", "validation_end_date": "31/12/2014",
    "test_start_date": "01/01/2015", "test_end_date": "31/12/2020",
    "device": "cuda:0", "seed": 42,
    "model": "handoff_forecast_lstm", "head": "cmal", "n_distributions": 3,
    "hidden_size": 128, "initial_forget_bias": 3, "output_dropout": 0.4,
    "forecast_overlap": 1, "seq_length": 365, "forecast_seq_length": 2, "lead_time": 2,   # TODO_CONFIRM: forecast_overlap semantics in your NH version
    "hindcast_inputs": ["precip_imerg_mm", "tmean_c"], "forecast_inputs": ["precip_ifs_mm", "tmean_c"],
    "static_attributes": ["area_km2", "slope_deg", "elev_mean_m"], "target_variables": ["streamflow"],
    "loss": "cmal", "optimizer": "Adam", "learning_rate": {0: 1e-3, 20: 5e-4, 30: 1e-4}, "batch_size": 256, "epochs": 40,
    "clip_gradient_norm": 1, "metrics": ["NSE", "KGE"], "dataset": "generic", "data_dir": "data/processed/stage1",
    "num_workers": 8, "log_interval": 5, "save_weights_every": 1,
}


def write_config(data_dir: Path, out: Path) -> Path:
    cfg = {**CONFIG, "data_dir": str(data_dir)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return out


def run_training(cfg: Path) -> None:
    try:
        from neuralhydrology.nh_run import start_run
    except ImportError as e:
        raise SystemExit("pip install 'dhara-ml[stage1]' (needs torch + neuralhydrology)") from e
    start_run(config_file=cfg)
