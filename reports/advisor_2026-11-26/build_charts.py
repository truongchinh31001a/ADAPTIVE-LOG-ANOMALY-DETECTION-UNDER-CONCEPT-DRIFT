"""Render advisor-report figures from audited experiment summaries; no model runs."""
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

def read(name):
    with (ROOT / "reports" / "tables" / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

plt.rcParams.update({"font.family": "Arial", "font.size": 9,
                     "axes.titlesize": 10, "axes.labelsize": 9,
                     "legend.fontsize": 8, "savefig.facecolor": "white"})
blue, orange = "#28628b", "#c66b31"
primary = read("primary_summary_audited_v1.csv")
stress = read("stress_v1_summary.csv")
fig, axes = plt.subplots(1, 2, figsize=(6.26, 2.8), gridspec_kw={"width_ratios": [1.6, 1]})
for ax in axes:
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, .25, .5, .75, 1])
    ax.grid(axis="y", alpha=.16)
    ax.set_axisbelow(True)
x = np.arange(6)
for j, (method, label, color) in enumerate([("static", "Static", blue), ("proposed", "Proposed", orange)]):
    rows = [next(r for r in primary if r["scenario_id"] == f"BGL_TEST_S{i}" and r["method"] == method) for i in range(1, 7)]
    axes[0].bar(x + (j - .5) * .34, [float(r["f1_mean"]) for r in rows], .34,
                yerr=[float(r["f1_std"]) for r in rows], capsize=2, label=label, color=color)
    rows = [next(r for r in stress if r["case"] == case and r["method"] == method) for case in ["S5", "S7", "S8"]]
    axes[1].bar(np.arange(3) + (j - .5) * .34, [float(r["common_recovery_f1_mean"]) for r in rows], .34,
                yerr=[float(r["common_recovery_f1_sample_sd"]) for r in rows], capsize=2, color=color)
axes[0].set_xticks(x, [f"S{i}" for i in range(1, 7)])
axes[0].set_title("(a) Overall F1 — 5 seeds", loc="left", pad=10)
axes[0].set_ylabel("F1")
axes[1].set_xticks(np.arange(3), ["S5\n5 cửa sổ", "S7\n10 cửa sổ", "S8\n20 cửa sổ"])
axes[1].set_title("(b) Recovery F1 — 3 seeds", loc="left", pad=10)
fig.legend(*axes[0].get_legend_handles_labels(), ncol=2, loc="lower center", frameon=False, bbox_to_anchor=(.5, .002))
fig.subplots_adjust(left=.085, right=.985, top=.85, bottom=.28, wspace=.32)
fig.savefig(OUT / "fig1_bgl_primary_stress.png", dpi=300)
plt.close(fig)

data = read("oov_study_v2_per_seed.csv")
fig, axes = plt.subplots(1, 2, figsize=(6.26, 2.8))
datasets = ["thunderbird", "hdfs_v1"]
labels = ["Thunderbird\nL20 / continuous", "HDFS\nL20 / block"]
for ax, field, gate, title, ylim in [
    (axes[0], "normal_fpr", 1, "(a) Normal FPR (%)", (0, 5.3)),
    (axes[1], "recall", 80, "(b) Anomaly recall (%)", (0, 112))]:
    vals = [[float(r[field]) * 100 for r in data if r["dataset"] == d] for d in datasets]
    ax.bar([0, 1], [np.mean(v) for v in vals], width=.5, yerr=[np.std(v, ddof=1) for v in vals],
           capsize=4, color=[blue, orange], zorder=2)
    for i, values in enumerate(vals):
        ax.scatter(np.array([-.08, 0, .08]) + i, values, s=12, color="#222222", zorder=3)
        ax.text(i, np.mean(values) + np.std(values, ddof=1) + (ylim[1] * .035),
                f"{np.mean(values):.2f}%", ha="center", fontsize=9)
    ax.axhline(gate, color="#9d3232", linestyle="--", linewidth=1, label=f"Gate: {gate}%", zorder=1)
    ax.set_ylim(*ylim)
    ax.set_xticks([0, 1], labels, fontsize=8)
    ax.set_title(title, loc="left", pad=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=.16, zorder=0)
    ax.legend(loc="upper right", frameon=False, fontsize=8)
fig.subplots_adjust(left=.085, right=.985, top=.85, bottom=.28, wspace=.38)
fig.savefig(OUT / "fig2_baseline_gates.png", dpi=300)
plt.close(fig)
print("Created two PNG figures from existing audited CSVs.")
