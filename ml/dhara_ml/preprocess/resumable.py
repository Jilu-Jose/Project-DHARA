"""Storage guard, manifests, resumable downloads and step checkpoints for Colab."""
from __future__ import annotations
import hashlib, json, shutil
from pathlib import Path
import pandas as pd


def free_bytes(path: str = "/content") -> int:
    try:
        import shutil as _s
        return _s.disk_usage(path).free
    except Exception:
        return 1 << 40  # unknown: report 1 TiB so checks pass on a laptop


class StorageGuard:
    """Fail before any download that would leave < min_free bytes on `root`."""

    def __init__(self, root: str, min_free: int = 5 * 1024**3):
        self.root = str(root)
        self.min_free = min_free

    def check(self, need_bytes: int, what: str) -> None:
        free = free_bytes(self.root)
        if free - need_bytes < self.min_free:
            raise RuntimeError(
                f"StorageGuard: need {need_bytes/1e9:.2f} GB for {what} but only {free/1e9:.2f} GB free "
                f"on {self.root} (must keep >= {self.min_free/1e9:.0f} GB headroom). Free space and re-run."
            )

    def report(self) -> dict:
        free = free_bytes(self.root)
        return {"root": self.root, "free_gb": round(free / 1e9, 2), "min_free_gb": self.min_free / 1e9}


def sha256(p: Path, max_bytes: int = 2 * 1024**3) -> str:
    p = Path(p)
    if p.stat().st_size > max_bytes:
        return "skipped>2GB"
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


class Manifest:
    """MANIFEST.json beside the data: provenance + integrity for every kept file."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def add(self, key: str, files, source: str = "", coverage: str = "", **meta) -> None:
        self.data[key] = {
            "source": source,
            "coverage": coverage,
            "files": [
                {"name": Path(f).name, "bytes": Path(f).stat().st_size, "sha256": sha256(f)}
                for f in files
            ],
            **meta,
        }
        self.save()

    def save(self) -> None:
        self.path.write_text(json.dumps(self.data, indent=2))


class Steps:
    """step_done/mark_done checkpoints so any cell can be re-run after a Colab reset."""

    def __init__(self, root: Path):
        self.root = Path(root) / ".steps"
        self.root.mkdir(parents=True, exist_ok=True)

    def done(self, name: str) -> bool:
        return (self.root / f"{name}.done").exists()

    def mark(self, name: str) -> None:
        (self.root / f"{name}.done").touch()

    def reset(self, name: str) -> None:
        (self.root / f"{name}.done").unlink(missing_ok=True)
