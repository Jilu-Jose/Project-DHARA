"""Publication figures for the paper (reliability, PR, NSE/KGE CDF, ablation)."""
from __future__ import annotations
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OR, GR, GY = "#F57C20", "#1E6B3A", "#6B7280"


def make_plots(m: dict, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    ev = m.get("events", {})
    rel = ev.get("reliability", {})
    if rel:
        fig, ax = plt.subplots(figsize=(4, 4))
        ax.plot([0, 1], [0, 1], "--", c=GY, lw=1)
        for k, pts in rel.items():
            ax.plot([p["p_mean"] for p in pts], [p["obs_freq"] for p in pts], "o-", label=k, c=OR if k == "A0" else GR)
        ax.set(xlabel="Forecast probability", ylabel="Observed frequency", title="Reliability"); ax.legend()
        paths.append(out / "reliability.png"); fig.savefig(paths[-1], dpi=200, bbox_inches="tight"); plt.close(fig)
    pr = ev.get("pr", {})
    if pr:
        fig, ax = plt.subplots(figsize=(4, 4))
        for k, pts in pr.items():
            ax.plot([p["recall"] for p in pts], [p["precision"] for p in pts], label=k, c=OR if k == "A0" else GR)
        ax.set(xlabel="Recall (POD)", ylabel="Precision", title="Precision-recall"); ax.legend()
        paths.append(out / "pr_curve.png"); fig.savefig(paths[-1], dpi=200, bbox_inches="tight"); plt.close(fig)
    s1 = m.get("stage1", {})
    if s1.get("nse_cdf"):
        fig, ax = plt.subplots(figsize=(4, 3.5))
        for key, c in (("nse_cdf", OR), ("kge_cdf", GR)):
            if s1.get(key):
                ax.plot([p["x"] for p in s1[key]], [p["y"] for p in s1[key]], c=c, label=key[:3].upper())
        ax.set(xlabel="Score", ylabel="CDF over basins", title="Stage 1 skill"); ax.legend()
        paths.append(out / "stage1_cdf.png"); fig.savefig(paths[-1], dpi=200, bbox_inches="tight"); plt.close(fig)
    ab = m.get("ablation", [])
    if ab:
        fig, ax = plt.subplots(figsize=(5, 3.2))
        ax.barh([a["name"] for a in ab], [a.get("dcsi") or 0 for a in ab], color=OR)
        ax.set(xlabel="Change in CSI vs A0", title="Ablation"); ax.axvline(0, c=GY, lw=1)
        paths.append(out / "ablation.png"); fig.savefig(paths[-1], dpi=200, bbox_inches="tight"); plt.close(fig)
    return paths
