"""Stage 1: NeuralHydrology hindcast-forecast LSTM with a CMAL head (paper Sec. V-B)."""
from __future__ import annotations
from pathlib import Path
import yaml

CONFIG = {
    "experiment_name": "dhara_stage1",
    "run_dir": "runs",
    "train_basin_file": "data/processed/stage1/basins_train.txt",
    "validation_basin_file": "data/processed/stage1/basins_val.txt",
    "test_basin_file": "data/processed/stage1/basins_test.txt",
    "train_start_date": "01/01/2001",
    "train_end_date": "31/12/2014",
    "validation_start_date": "01/01/2015",
    "validation_end_date": "31/12/2018",
    "test_start_date": "01/01/2019",
    "test_end_date": "31/12/2020",
    "device": "cuda:0",
    "seed": 42,
    "validate_every": 1,
    "validate_n_random_basins": 4,
    "cache_validation_data": True,
    "model": "handoff_forecast_lstm",
    "head": "cmal",
    "n_distributions": 3,
    "n_samples": 100,
    "negative_sample_handling": "clip",
    "hidden_size": 128,
    "hindcast_hidden_size": 128,
    "forecast_hidden_size": 128,
    "state_handoff_network": {"hiddens": [128], "activation": "tanh", "dropout": 0.0},
    "initial_forget_bias": 3,
    "output_dropout": 0.4,
    "forecast_overlap": 1,
    "seq_length": 365,
    "forecast_seq_length": 2,
    "predict_last_n": 2,
    "dynamic_inputs": ["precip_imerg_mm", "precip_ifs_mm", "tmean_c"],
    "hindcast_inputs": ["precip_imerg_mm", "tmean_c"],
    "forecast_inputs": ["precip_ifs_mm", "tmean_c"],
    "static_attributes": ["area_km2", "slope_deg", "elev_mean_m"],
    "target_variables": ["streamflow"],
    "loss": "CMALLoss",
    "optimizer": "Adam",
    "learning_rate": {0: 1e-3, 20: 5e-4, 30: 1e-4},
    "batch_size": 128,
    "epochs": 40,
    "clip_gradient_norm": 1,
    "metrics": ["NSE", "KGE"],
    "dataset": "generic",
    "data_dir": "data/processed/stage1",
    "num_workers": 2,
    "log_interval": 5,
    "save_weights_every": 1,
}


def write_config(data_dir: Path, out: Path, overrides: dict | None = None) -> Path:
    cfg = {
        **CONFIG,
        "data_dir": str(data_dir),
        "train_basin_file": str(data_dir / "basins_train.txt"),
        "validation_basin_file": str(data_dir / "basins_val.txt"),
        "test_basin_file": str(data_dir / "basins_test.txt"),
        **(overrides or {}),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg, sort_keys=False))
    return out


def run_training(cfg: Path) -> None:
    try:
        from neuralhydrology.nh_run import start_run
    except ImportError as e:
        raise SystemExit("pip install 'dhara-ml[stage1]' (needs torch + neuralhydrology)") from e
    start_run(config_file=cfg)
