"""
Generate 5 Publication-Grade Figures for the Single-Column Paper:
1. fig_taxonomy_tree.png               -- Taxonomy tree (modeled after DSJ Fig. 1 style)
2. fig_depso_convergence.png           -- Equal-NFE convergence: DE vs PSO vs Hybrid A-DEPSO
3. fig_nlos_floorplan_comparison.png   -- Obstructed Room A: Corner vs Proposed A-DEPSO+COF-GDOP
4. fig_vertical_stagger_vdop.png       -- Vertical stagger delta_z vs VDOP & Z-axis RMSE
5. fig_public_validation_corrector.png -- Dual-log AUVSL validation + Stage-2 residual corrector

Reads exact verified data from: data/novelty_experiments.json
"""

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "mpl_indoor"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch
import numpy as np

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
DATA_PATH = REPO_ROOT / "data" / "novelty_experiments.json"
FIG_DIR = REPO_ROOT / "Research_Figures"
FIG_DIR.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.edgecolor": "#1F2937",
    "axes.linewidth": 0.9,
    "figure.dpi": 300,
})


def draw_box(ax, x, y, w, h, text, fc="#F8FAFC", ec="#1E293B", lw=1.1, fs=7.5, bold=False, tc="#0F172A"):
    box = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.005,rounding_size=0.012",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3,
    )
    ax.add_patch(box)
    ax.text(
        x, y, text, ha="center", va="center",
        fontsize=fs, fontweight="bold" if bold else "normal",
        color=tc, zorder=4, linespacing=1.18,
    )


def make_taxonomy_tree():
    """Fig. 1: DSJ-style taxonomy tree of 3D UWB localization & anchor optimization."""
    fig, ax = plt.subplots(figsize=(8.6, 4.1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Root node
    draw_box(ax, 0.50, 0.90, 0.44, 0.11, "3D UWB Indoor Localization &\nAnchor Placement Frameworks",
             fc="#1E293B", ec="#0F172A", lw=1.3, fs=9, bold=True, tc="#FFFFFF")

    # Level 1 categories (generous spacing; citations matched to [1]-[23])
    l1 = [
        (0.125, 0.65, 0.21, 0.115, "Geometric /\nDeterministic\n[2], [5], [6], [7]", "#E2E8F0"),
        (0.375, 0.65, 0.22, 0.115, "Metaheuristic\nAnchor Optimization\n[8], [15]–[19]", "#DBEAFE"),
        (0.625, 0.65, 0.21, 0.115, "Multi-Sensor\nFusion (Extra HW)\n[12], [13]", "#FEF3C7"),
        (0.875, 0.65, 0.21, 0.115, "ML & Physics-Guided\nNLOS Correction\n[10], [14], This Work", "#DCFCE7"),
    ]
    for x, y, w, h, txt, fc in l1:
        ax.plot([0.50, x], [0.84, y + h / 2 + 0.005], color="#334155", lw=1.1, zorder=1)
        draw_box(ax, x, y, w, h, txt, fc=fc, ec="#334155", fs=7.2, bold=True)

    # Level 2 leaves (zero box overlap)
    leaves = [
        (0.125, [(0.068, 0.40, 0.102, "LLS / TRF\nNLLS [2]"), (0.182, 0.40, 0.102, "Coplanar\nILS [5]"), (0.125, 0.21, 0.20, "Staggered Corner &\nWall Baselines [6]")]),
        (0.375, [(0.316, 0.40, 0.104, "Standalone\nDE [8], [17]"), (0.434, 0.40, 0.104, "Standalone\nPSO [15], [19]"), (0.375, 0.20, 0.22, "Hybrid A-DEPSO +\nCOF-GDOP (Novelty 1 & 2)")]),
        (0.625, [(0.568, 0.40, 0.100, "UWB +\nBaro [12]"), (0.682, 0.40, 0.100, "Dual-Baro\nKF [13]"), (0.625, 0.21, 0.20, "Cost: Extra Tag HW\n& Calibration Drift")]),
        (0.875, [(0.816, 0.40, 0.102, "XGBoost\nNLOS [10],[14]"), (0.932, 0.40, 0.102, "RBF-Ridge\nBias Corr."), (0.875, 0.20, 0.215, "Physics-Guided Z-Corr.\nNo Extra HW (Novelty 3)")]),
    ]
    for px, children in leaves:
        for cx, cy, cw, ctxt in children:
            is_ours = "Novelty" in ctxt
            ax.plot([px, cx], [0.595 if cy > 0.30 else 0.34, cy + 0.052], color="#64748B", lw=0.9, ls="--" if cy < 0.30 else "-", zorder=1)
            draw_box(
                ax, cx, cy, cw, 0.105 if cy > 0.30 else 0.115, ctxt,
                fc="#0F172A" if is_ours else "#FFFFFF",
                ec="#0F172A" if is_ours else "#64748B",
                lw=1.3 if is_ours else 0.9,
                fs=6.6 if not is_ours else 6.8,
                bold=is_ours,
                tc="#FFFFFF" if is_ours else "#0F172A",
            )

    ax.text(0.50, 0.05, "Highlighted dark nodes denote the three core novelties implemented and benchmarked in this study (zero extra tag hardware required).",
            ha="center", va="center", fontsize=7.6, style="italic", color="#334155")

    plt.tight_layout(pad=0.3)
    plt.savefig(FIG_DIR / "fig_taxonomy_tree.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_convergence_plot(data: dict):
    """Fig. 2: Equal-NFE Convergence Comparison (DE vs PSO vs Hybrid A-DEPSO)."""
    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.0), sharey=False)
    labels = [("room_a", "Room A (10×10×2.74 m)"), ("room_b", "Room B (16×11×2.74 m)"), ("room_c", "Room C (17×11×2.74 m)")]
    styles = [
        ("de_gdop", "Standalone DE (GDOP)", "#64748B", "--", "o"),
        ("pso_gdop", "Standalone PSO (GDOP)", "#D97706", "-.", "s"),
        ("depso_gdop", "Hybrid A-DEPSO (GDOP) [N1]", "#0F766E", "-", "^"),
    ]
    for ax, (rkey, title) in zip(axes, labels):
        conv = data["room_benchmarks_nlos"][rkey]["convergence_mean"]
        pop = data["metadata"]["pop_size"]
        for key, lbl, col, ls, mk in styles:
            y = np.array(conv[key])
            x = np.arange(len(y)) * pop + pop  # exact function evaluations (NFE)
            ax.plot(x, y, label=lbl, color=col, linestyle=ls, linewidth=1.6, marker=mk, markersize=3.2, markevery=5)
        ax.set_title(title, fontsize=9, fontweight="bold")
        ax.set_xlabel("Function Evaluations (NFE)", fontsize=8)
        if rkey == "room_a":
            ax.set_ylabel("Mean GDOP Objective (5-Seed Avg.)", fontsize=8)
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.tick_params(labelsize=7.5)

    handles, leg_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, leg_labels, loc="upper center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 1.07))
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FIG_DIR / "fig_depso_convergence.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_nlos_floorplan(data: dict):
    """Fig. 3: Obstructed Room A Floorplan — Staggered Corner vs Proposed A-DEPSO+COF-GDOP."""
    rb = data["room_benchmarks_nlos"]["room_a"]
    Lx, Ly = rb["dimensions"][0], rb["dimensions"][1]
    obstacles = rb["obstacles"]
    corner_anc = np.array(rb["corner_anchors"])
    cof_anc = np.array(rb["best_anchors_cof"])

    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.8), sharex=True, sharey=True)
    panels = [
        (axes[0], corner_anc, f"(a) Staggered Corner Baseline\nRMSE = {rb['corner_staggered']['rmse_3d']:.3f} m | NLOS = {rb['corner_staggered']['nlos_blocked_pct']:.1f}%", "#DC2626"),
        (axes[1], cof_anc, f"(b) Proposed A-DEPSO + COF-GDOP\nRMSE = {rb['depso_cof']['rmse_3d_mean']:.3f} m | NLOS = {rb['depso_cof']['nlos_blocked_pct']:.1f}%", "#0F766E"),
    ]

    for ax, anc, title, color in panels:
        ax.set_xlim(0, Lx)
        ax.set_ylim(0, Ly)
        ax.set_aspect("equal")
        ax.set_facecolor("#F8FAFC")
        ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)

        # Draw obstacles
        for i, obs in enumerate(obstacles):
            xmin, ymin = obs["min_pt"][0], obs["min_pt"][1]
            w = obs["max_pt"][0] - xmin
            h = obs["max_pt"][1] - ymin
            fc = "#64748B" if obs["material"] == "concrete" else "#94A3B8"
            hatch = "///" if obs["material"] == "concrete" else "xxx"
            rect = patches.Rectangle((xmin, ymin), w, h, facecolor=fc, edgecolor="#0F172A", lw=1.0, hatch=hatch, alpha=0.82, zorder=2)
            ax.add_patch(rect)
            lbl = "Pillar" if obs["material"] == "concrete" else "Metal\nRack"
            ax.text(xmin + w / 2, ymin + h / 2, lbl, ha="center", va="center", fontsize=6.5, color="#FFFFFF", fontweight="bold", zorder=3)

        # Draw wall-mounting tolerance strip (0.5 m inside perimeter)
        wall_band = patches.Rectangle((0.5, 0.5), Lx - 1.0, Ly - 1.0, fill=False, edgecolor="#334155", ls="--", lw=0.8, alpha=0.6)
        ax.add_patch(wall_band)

        # Plot anchors colored by elevation (group overlapping XY pairs cleanly)
        low_mask = anc[:, 2] < 1.37
        ax.scatter(anc[low_mask, 0], anc[low_mask, 1], s=85, c="#2563EB", marker="o", edgecolor="#0F172A", lw=0.9, zorder=5, label="Low Anchor (z < 1.37 m)")
        ax.scatter(anc[~low_mask, 0], anc[~low_mask, 1], s=95, c=color, marker="^", edgecolor="#0F172A", lw=0.9, zorder=5, label="High Anchor (z ≥ 1.37 m)")

        clusters = []
        for a in anc:
            placed = False
            for cl in clusters:
                cx = float(np.mean([p[0] for p in cl]))
                cy = float(np.mean([p[1] for p in cl]))
                if np.hypot(a[0] - cx, a[1] - cy) < 0.75:
                    cl.append((float(a[0]), float(a[1]), float(a[2])))
                    placed = True
                    break
            if not placed:
                clusters.append([(float(a[0]), float(a[1]), float(a[2]))])
        for pts in clusters:
            gx = float(np.mean([p[0] for p in pts]))
            gy = float(np.mean([p[1] for p in pts]))
            zs_sorted = sorted([p[2] for p in pts])
            lbl = f"z={zs_sorted[0]:.2f}" if len(zs_sorted) == 1 else f"z={zs_sorted[0]:.2f}/{zs_sorted[-1]:.2f}"
            if gx < 1.0 and 0.4 < gy < 1.5:
                ox, oy, ha = 0, 14, "left"
            elif gx < 1.0:
                ox, oy, ha = 8, 9 if gy < 1.5 else -12, "left"
            elif gx > 9.0:
                ox, oy, ha = -8, 9 if gy < 1.5 else -12, "right"
            else:
                ox, oy, ha = 0, 10 if gy < 5.0 else -13, "center"
            ax.annotate(lbl, (gx, gy), textcoords="offset points", xytext=(ox, oy),
                        ha=ha, fontsize=5.9, color="#0F172A", fontweight="bold",
                        bbox=dict(boxstyle="round,pad=0.14", fc="#FFFFFF", ec="none", alpha=0.90), zorder=6)

        ax.set_title(title, fontsize=8.8, fontweight="bold", pad=8)
        ax.set_xlabel("X (m)", fontsize=8)

    axes[0].set_ylabel("Y (m)", fontsize=8)
    # Single clean legend above both panels (zero floorplan occlusion!)
    from matplotlib.lines import Line2D
    leg_elems = [
        Line2D([0], [0], marker="o", color="w", label="Low Anchor (z < 1.37 m)", markerfacecolor="#2563EB", markeredgecolor="#0F172A", markersize=8),
        Line2D([0], [0], marker="^", color="w", label="High Anchor — Corner (z ≥ 1.37 m)", markerfacecolor="#DC2626", markeredgecolor="#0F172A", markersize=8.5),
        Line2D([0], [0], marker="^", color="w", label="High Anchor — A-DEPSO+COF (z ≥ 1.37 m)", markerfacecolor="#0F766E", markeredgecolor="#0F172A", markersize=8.5),
    ]
    fig.legend(handles=leg_elems, loc="upper center", ncol=3, frameon=False, fontsize=7.6, bbox_to_anchor=(0.5, 1.05))
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FIG_DIR / "fig_nlos_floorplan_comparison.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_stagger_curve(data: dict):
    """Fig. 4: Vertical Stagger delta_z vs VDOP and Z-Axis RMSE."""
    rows = data["vertical_stagger_sweep"]
    dz = np.array([r["delta_z_m"] for r in rows])
    vdop = np.array([r["mean_vdop"] for r in rows])
    rmse_z = np.array([r["rmse_z_m"] for r in rows]) * 100.0  # cm
    rmse_xy = np.array([r["rmse_xy_m"] for r in rows]) * 100.0  # cm

    fig, ax1 = plt.subplots(figsize=(6.8, 3.3))
    c1, c2 = "#0F766E", "#DC2626"

    ln1 = ax1.plot(dz, rmse_z, color=c1, marker="o", lw=1.8, markersize=5, label="Vertical (Z) RMSE (cm)")
    ln2 = ax1.plot(dz, rmse_xy, color="#2563EB", marker="s", ls="--", lw=1.4, markersize=4, label="Horizontal (X-Y) RMSE (cm)")
    ax1.set_xlabel("Vertical Anchor Stagger Δz = z_high − z_low (m)  [Room Height H = 2.7432 m]", fontsize=8.5)
    ax1.set_ylabel("Positioning RMSE (cm)", fontsize=8.5, color=c1)
    ax1.tick_params(labelsize=8)
    ax1.grid(True, linestyle=":", alpha=0.55)

    ax2 = ax1.twinx()
    ln3 = ax2.plot(dz, vdop, color=c2, marker="^", ls="-.", lw=1.5, markersize=4.5, label="Mean VDOP (right axis)")
    ax2.set_ylabel("Mean Vertical Dilution of Precision (VDOP)", fontsize=8.5, color=c2)
    ax2.tick_params(labelsize=8, colors=c2)

    ax1.axvline(1.0, color="#334155", ls=":", lw=1.1)
    ax1.text(1.04, max(rmse_z) * 0.80, "Minimum Practical\nStagger Δz ≈ 1.0 m", fontsize=7.0, color="#1E293B", fontweight="bold")

    lns = ln1 + ln2 + ln3
    ax1.legend(lns, [l.get_label() for l in lns], loc="upper right", fontsize=7.4, frameon=True, facecolor="#FFFFFF")
    ax1.set_title("Eliminating the Coplanar Ceiling Trap via Anchor Vertical Staggering", fontsize=9.5, fontweight="bold")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_vertical_stagger_vdop.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def make_public_validation_plot(data: dict):
    """Fig. 5: Dual-Log Public GitHub Validation + Stage-2 Physics-Guided Residual Corrector."""
    pv = data["public_validation"]
    lc = pv["complex_out"]["public_metrics"]
    ll = pv["long_out"]["public_metrics"]
    sc = pv["complex_out"]["sim_matched_metrics"]
    sl = pv["long_out"]["sim_matched_metrics"]
    t_cl = pv["cross_trajectory_corrector"]["train_complex_test_long"]
    t_lc = pv["cross_trajectory_corrector"]["train_long_test_complex"]
    ca = data["corrector_room_a_nlos"]["coplanar_ceiling"]
    cn = data["corrector_room_a_nlos"]["depso_cof"]

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.4))

    # Left panel: Dual-log Public Dataset vs Matched Simulator
    cats = ["complex_out\nXY RMSE", "complex_out\nZ RMSE", "long_out\nXY RMSE", "long_out\nZ RMSE"]
    pub_vals = [lc["rmse_xy_m"], lc["rmse_z_m"], ll["rmse_xy_m"], ll["rmse_z_m"]]
    sim_vals = [sc["rmse_xy_m"], sc["rmse_z_m"], sl["rmse_xy_m"], sl["rmse_z_m"]]
    x = np.arange(len(cats))
    w = 0.36
    b1 = axes[0].bar(x - w / 2, pub_vals, w, label="Public GitHub Dataset [3]", color="#1E293B")
    b2 = axes[0].bar(x + w / 2, sim_vals, w, label="Our Simulator (Matched σ)", color="#0F766E")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            axes[0].text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=6.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(cats, fontsize=7.5)
    axes[0].set_ylabel("RMSE (m)", fontsize=8.5)
    axes[0].set_title("(a) Dual-Log Validation (3,442 Frames)\nXY Matches; Coplanar Z Explodes", fontsize=8.8, fontweight="bold")
    axes[0].set_ylim(0, max(pub_vals) * 1.22)
    axes[0].grid(axis="y", linestyle=":", alpha=0.55)
    axes[0].legend(fontsize=7.0, frameon=True)

    # Right panel: Stage-1 NLLS vs Stage-2 Physics-Guided Corrector
    cats2 = ["AUVSL\n(c→l) Z", "AUVSL\n(l→c) Z", "Room A\nCoplanar 3D", "Room A\nA-DEPSO 3D"]
    s1 = [t_cl["stage1_rmse_z_m"], t_lc["stage1_rmse_z_m"], ca["stage1_rmse_3d"], cn["stage1_rmse_3d"]]
    s2 = [t_cl["corrected_rmse_z_m"], t_lc["corrected_rmse_z_m"], ca["stage2_rmse_3d"], cn["stage2_rmse_3d"]]
    x2 = np.arange(len(cats2))
    b3 = axes[1].bar(x2 - w / 2, s1, w, label="Stage-1 LLS+TRF NLLS", color="#64748B")
    b4 = axes[1].bar(x2 + w / 2, s2, w, label="Stage-2 Physics-Guided [N3]", color="#2563EB")
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.2f}", ha="center", va="bottom", fontsize=6.5)
    axes[1].set_xticks(x2)
    axes[1].set_xticklabels(cats2, fontsize=7.5)
    axes[1].set_ylabel("RMSE (m)", fontsize=8.5)
    axes[1].set_title("(b) Stage-2 Residual Bias Correction\nZero Extra Hardware (Cross-Evaluated)", fontsize=8.8, fontweight="bold")
    axes[1].set_ylim(0, max(s1) * 1.22)
    axes[1].grid(axis="y", linestyle=":", alpha=0.55)
    axes[1].legend(fontsize=7.0, frameon=True)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_public_validation_corrector.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    make_taxonomy_tree()
    make_convergence_plot(data)
    make_nlos_floorplan(data)
    make_stagger_curve(data)
    make_public_validation_plot(data)
    print("Generated all 5 publication-grade figures in:", FIG_DIR)


if __name__ == "__main__":
    main()
