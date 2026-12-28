"""
Regenerate the revised paper figures from data/revised_experiments.json:
  1. fig_public_validation_corrector.png -- Fixes [3] -> [4] (AUVSL!) and plots
     leak-free Stage-2 results across ALL THREE rooms (A, B, C) + AUVSL Z recovery.
  2. fig_depso_convergence.png           -- Fair same-objective COF-GDOP convergence:
     DE+COF-GDOP vs PSO+COF-GDOP vs A-DEPSO+COF-GDOP (NFE = 720, 5 seeds).
  3. fig_noise_crossover.png             -- Noise-regime sweep (sigma = 0.05-0.19 m)
     honestly comparing Coplanar Ceiling vs Corner Staggered vs DE+COF vs A-DEPSO+COF.
"""

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "mpl_indoor"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
DATA_PATH = REPO_ROOT / "data" / "revised_experiments.json"
FIG_DIR = REPO_ROOT / "Research_Figures"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": "#1E293B",
    "axes.linewidth": 0.85,
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "figure.dpi": 300,
})


def clean_spines(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def make_public_and_stage2(data: dict):
    pv = data["public_validation"]
    lc = pv["complex_out"]["public_metrics"]
    ll = pv["long_out"]["public_metrics"]
    sc = pv["complex_out"]["sim_matched_metrics"]
    sl = pv["long_out"]["sim_matched_metrics"]
    cr = data["corrector_leak_free"]

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.35))

    # (a) Dual-log public GitHub validation (FIXED [3] -> [4]!)
    cats = ["complex_out\nXY RMSE", "complex_out\nZ RMSE", "long_out\nXY RMSE", "long_out\nZ RMSE"]
    pub_vals = [lc["rmse_xy_m"], lc["rmse_z_m"], ll["rmse_xy_m"], ll["rmse_z_m"]]
    sim_vals = [sc["rmse_xy_m"], sc["rmse_z_m"], sl["rmse_xy_m"], sl["rmse_z_m"]]
    x = np.arange(len(cats))
    w = 0.36
    b1 = axes[0].bar(x - w / 2, pub_vals, w, label="Public GitHub Dataset [4]", color="#1E293B", edgecolor="#0F172A", lw=0.4)
    b2 = axes[0].bar(x + w / 2, sim_vals, w, label=r"Simulator (Matched $\sigma$)", color="#0F766E", edgecolor="#0F172A", lw=0.4)
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=6.4)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cats, fontsize=7.4)
    axes[0].set_ylabel("RMSE (m)", fontsize=8.3)
    axes[0].set_title("(a) Dual-Log Validation (3,442 Frames)", fontsize=8.7, fontweight="bold", pad=6)
    axes[0].set_ylim(0, max(pub_vals) * 1.24)
    axes[0].grid(axis="y", linestyle=":", color="#CBD5E1", alpha=0.8)
    axes[0].set_axisbelow(True)
    axes[0].legend(fontsize=6.9, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    clean_spines(axes[0])

    # (b) Leak-free Stage-2 across ALL 3 rooms (A, B, C) for A-DEPSO+COF and Coplanar Ceiling
    cats2 = ["Room A\nCoplanar", "Room A\nA-DEPSO", "Room B\nCoplanar", "Room B\nA-DEPSO", "Room C\nCoplanar", "Room C\nA-DEPSO"]
    s1 = [
        cr["room_a"]["coplanar_ceiling"]["stage1_rmse_3d"],
        cr["room_a"]["depso_cof"]["stage1_rmse_3d"],
        cr["room_b"]["coplanar_ceiling"]["stage1_rmse_3d"],
        cr["room_b"]["depso_cof"]["stage1_rmse_3d"],
        cr["room_c"]["coplanar_ceiling"]["stage1_rmse_3d"],
        cr["room_c"]["depso_cof"]["stage1_rmse_3d"],
    ]
    s2 = [
        cr["room_a"]["coplanar_ceiling"]["stage2_rmse_3d"],
        cr["room_a"]["depso_cof"]["stage2_rmse_3d"],
        cr["room_b"]["coplanar_ceiling"]["stage2_rmse_3d"],
        cr["room_b"]["depso_cof"]["stage2_rmse_3d"],
        cr["room_c"]["coplanar_ceiling"]["stage2_rmse_3d"],
        cr["room_c"]["depso_cof"]["stage2_rmse_3d"],
    ]
    x2 = np.arange(len(cats2))
    b3 = axes[1].bar(x2 - w / 2, s1, w, label="Stage-1 LLS+TRF NLLS", color="#64748B", edgecolor="#0F172A", lw=0.4)
    b4 = axes[1].bar(x2 + w / 2, s2, w, label="Stage-2 RBF-Ridge (No NLOS Feat.)", color="#1D4ED8", edgecolor="#0F172A", lw=0.4)
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=5.9)
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels(cats2, fontsize=6.9)
    axes[1].set_ylabel("3D RMSE (m)", fontsize=8.3)
    axes[1].set_title("(b) Leak-Free Stage-2 Bias Correction (Rooms A–C)", fontsize=8.7, fontweight="bold", pad=6)
    axes[1].set_ylim(0, max(s1) * 1.24)
    axes[1].grid(axis="y", linestyle=":", color="#CBD5E1", alpha=0.8)
    axes[1].set_axisbelow(True)
    axes[1].legend(fontsize=6.6, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", loc="upper left")
    clean_spines(axes[1])

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_public_validation_corrector.png", bbox_inches="tight", pad_inches=0.08, dpi=300)
    plt.close(fig)


def make_cof_convergence(data: dict):
    """Fair same-objective COF-GDOP convergence: DE+COF vs PSO+COF vs A-DEPSO+COF."""
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 2.95), sharey=False)
    labels = [("room_a", "Room A (10×10×2.74 m)"), ("room_b", "Room B (16×11×2.74 m)"), ("room_c", "Room C (17×11×2.74 m)")]
    styles = [
        ("de_cof", "Standalone DE (COF-GDOP)", "#64748B", "--", "o"),
        ("pso_cof", "Standalone PSO (COF-GDOP)", "#B45309", "-.", "s"),
        ("depso_cof", "Hybrid A-DEPSO (COF-GDOP)", "#0F766E", "-", "^"),
    ]
    pop = data["metadata"]["pop_size"]
    for ax, (rk, title) in zip(axes, labels):
        conv = data["room_benchmarks_2x3"][rk]["convergence_mean"]
        for key, lbl, col, ls, mk in styles:
            y = np.array(conv[key])
            x = np.arange(len(y)) * pop + pop
            ax.plot(x, y, label=lbl, color=col, linestyle=ls, linewidth=1.55, marker=mk, markersize=3.1, markevery=5)
        ax.set_title(title, fontsize=8.5, fontweight="bold", pad=5)
        ax.set_xlabel("Function Evaluations (NFE)", fontsize=7.9)
        if rk == "room_a":
            ax.set_ylabel("Mean COF-GDOP Objective (5 Seeds)", fontsize=7.9)
        ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)
        ax.tick_params(labelsize=7.3)
        clean_spines(ax)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=3, frameon=False, fontsize=7.8, bbox_to_anchor=(0.5, 1.07))
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FIG_DIR / "fig_depso_convergence.png", bbox_inches="tight", pad_inches=0.08, dpi=300)
    plt.close(fig)


def make_noise_crossover(data: dict):
    """Noise-regime sweep (sigma = 0.05-0.19 m) across Rooms A, B, and C."""
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 2.95), sharey=True)
    specs = [("room_a", "Room A (Racks: 2.15 m)"), ("room_b", "Room B (Racks: 2.20 m)"), ("room_c", "Room C (Partitions: 2.35 m)")]
    lines = [
        ("coplanar_ceiling", "Coplanar Ceiling (z=2.70 m)", "#1E293B", "-", "o"),
        ("corner_staggered", "Corner Staggered (wall)", "#B91C1C", ":", "d"),
        ("de_cof", "DE + COF-GDOP (wall)", "#64748B", "--", "s"),
        ("depso_cof", "A-DEPSO + COF-GDOP (wall)", "#0F766E", "-.", "^"),
    ]
    for ax, (rk, title) in zip(axes, specs):
        rows = data["noise_crossover"][rk]
        sigs = np.array([r["sigma_m"] for r in rows])
        for key, lbl, col, ls, mk in lines:
            ys = np.array([r[key]["rmse_3d"] for r in rows])
            ax.plot(sigs, ys, label=lbl, color=col, linestyle=ls, linewidth=1.55, marker=mk, markersize=4.2)
        ax.set_title(title, fontsize=8.4, fontweight="bold", pad=5)
        ax.set_xlabel(r"LOS Ranging Noise $\sigma$ (m)", fontsize=7.9)
        ax.set_xticks([0.05, 0.10, 0.15, 0.19])
        if rk == "room_a":
            ax.set_ylabel("3D RMSE (m)", fontsize=8.0)
        ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)
        ax.tick_params(labelsize=7.3)
        clean_spines(ax)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=4, frameon=False, fontsize=7.2, bbox_to_anchor=(0.5, 1.07))
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FIG_DIR / "fig_noise_crossover.png", bbox_inches="tight", pad_inches=0.08, dpi=300)
    plt.close(fig)


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    make_public_and_stage2(data)
    make_cof_convergence(data)
    make_noise_crossover(data)
    print("Regenerated 3 revised figures cleanly.")


if __name__ == "__main__":
    main()
