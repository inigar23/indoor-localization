"""
Regenerate the 5 paper figures with visual defects into spotless, uniform
Elsevier / JESTECH publication style:
  - Pure white background, Times New Roman serif, 300 DPI
  - Zero clipped internal suptitles (captions sit below images in JESTECH)
  - Zero LaTeX/escape typos (fixes 'N = 8o7' -> 'N = 8 -> 7' and raw 'z_high - z_low')
  - Clean minimalist axes (top/right spines hidden on 2D plots, subtle dotted grid)
  - Harmonized Navy (#1E293B) / Teal (#0F766E) / Blue (#1D4ED8) / Slate (#64748B) /
    Amber (#B45309) / Brick (#B91C1C) palette matching the other 4 novelty figures.
"""

import json
import os
import pickle
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "mpl_indoor"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")
sys.path.insert(0, str(REPO_ROOT))

CACHE_PATH = REPO_ROOT / "data" / "experiments_cache.pkl"
NOV_PATH = REPO_ROOT / "data" / "novelty_experiments.json"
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


def make_fig1_rooms():
    """Clean 3D wireframe diagrams of Rooms A, B, C with unclipped Z-axis labels."""
    from core.geometry import Room
    from core.simulation import AnchorPlacementGenerator, generate_measurements
    from core.estimator import Multilateration3DEstimator

    fig = plt.figure(figsize=(9.6, 3.1))
    specs = [
        ("room_a", "Room A: 10 m × 10 m × 9 ft", np.array([5.2, 4.8, 1.35])),
        ("room_b", "Room B: 16 m × 11 m × 9 ft", np.array([8.0, 5.5, 1.35])),
        ("room_c", "Room C: 17 m × 11 m × 9 ft", np.array([8.5, 5.5, 1.35])),
    ]
    for idx, (rk, title, tgt) in enumerate(specs, start=1):
        room = Room(rk)
        Lx, Ly, Lz = room.length, room.width, room.height
        anc = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=8)
        meas, _, _ = generate_measurements(tgt, anc, noise_sigma=0.05, seed=42)
        est = Multilateration3DEstimator(room).estimate(anc, meas, true_pos=tgt).estimated_pos

        ax = fig.add_subplot(1, 3, idx, projection="3d")
        ax.set_facecolor("#FFFFFF")
        for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
            pane.fill = False
            pane.set_edgecolor("#CBD5E1")
        ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.65)

        xx, yy = np.meshgrid([0, Lx], [0, Ly])
        ax.plot_wireframe(xx, yy, np.zeros_like(xx), color="#64748B", alpha=0.6, linewidth=0.9)
        ax.plot_wireframe(xx, yy, np.full_like(xx, Lz), color="#1E293B", alpha=0.6, linewidth=0.9)
        for x in (0, Lx):
            for y in (0, Ly):
                ax.plot([x, x], [y, y], [0, Lz], color="#1E293B", alpha=0.55, linewidth=0.8)

        ax.scatter(anc[:, 0], anc[:, 1], anc[:, 2], color="#0F766E", s=34, edgecolor="#0F172A", linewidth=0.5, depthshade=False, label="Anchors (N=8)")
        ax.scatter([tgt[0]], [tgt[1]], [tgt[2]], color="#B45309", s=46, marker="o", edgecolor="#0F172A", linewidth=0.5, depthshade=False, label="True Tag")
        ax.scatter([est[0]], [est[1]], [est[2]], color="#B91C1C", s=42, marker="^", edgecolor="#0F172A", linewidth=0.5, depthshade=False, label="Estimated Pos.")

        ax.set_title(title, fontsize=8.3, fontweight="bold", pad=4, color="#0F172A")
        ax.set_xlabel("X (m)", fontsize=7.2, labelpad=1)
        ax.set_ylabel("Y (m)", fontsize=7.2, labelpad=1)
        ax.set_zlabel("Z (m)", fontsize=7.2, labelpad=2)
        ax.set_xlim(0, Lx)
        ax.set_ylim(0, Ly)
        ax.set_zlim(0, Lz)
        ax.set_zticks([0.0, 1.0, 2.0, 2.74])
        ax.tick_params(labelsize=6.3, pad=0)
        ax.view_init(elev=24, azim=-52)
        if idx == 1:
            ax.legend(loc="upper left", bbox_to_anchor=(-0.05, 1.02), fontsize=6.4, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    fig.subplots_adjust(left=0.02, right=0.96, bottom=0.08, top=0.90, wspace=0.18)
    plt.savefig(FIG_DIR / "fig1_room_architectures_3d.png", bbox_inches="tight", pad_inches=0.18, dpi=300)
    plt.close(fig)


def make_fig2_strategy_bars(cache: dict):
    """Open-room topology benchmark bars (Rooms A and B) with zero clipping."""
    short_labels = {
        "Corner-Based Placement": "Corner",
        "Wall-Based Placement": "Wall",
        "Vertically Distributed Placement": "Vert. Dist.",
        "Interior Placement": "Interior",
        "Random Placement": "Random",
        "Deliberately Poor: Coplanar Ceiling Anchors": "Coplanar\n(Ceiling)",
        "Deliberately Poor: Collinear Anchors": "Collinear",
        "Deliberately Poor: Clustered in Corner": "Clustered",
        "Optimization-Based Placement (DE)": "Opt. (DE)",
    }
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.3), sharey=True)
    for ax, (rk, title) in zip(axes, [("room_a", "(a) Room A (10 × 10 × 2.74 m)"), ("room_b", "(b) Room B (16 × 11 × 2.74 m)")]):
        items = cache["strategy_benchmark"][rk]
        names = [short_labels.get(it["strategy_name"], it["strategy_name"]) for it in items]
        rmses = [it["rmse"] for it in items]
        p95s = [it["p95_error"] for it in items]
        x = np.arange(len(names))
        w = 0.37

        colors_r = []
        colors_p = []
        for it in items:
            nm = it["strategy_name"]
            if "Deliberately Poor" in nm:
                colors_r.append("#B91C1C")
                colors_p.append("#FCA5A5")
            elif "Optimization" in nm:
                colors_r.append("#0F766E")
                colors_p.append("#99F6E4")
            else:
                colors_r.append("#1E293B")
                colors_p.append("#94A3B8")

        ax.bar(x - w / 2, rmses, w, color=colors_r, edgecolor="#0F172A", linewidth=0.4, label="RMSE (m)")
        ax.bar(x + w / 2, p95s, w, color=colors_p, edgecolor="#334155", linewidth=0.4, label="P95 Error (m)")

        # Annotate Corner & DE RMSE cleanly
        ax.text(x[0] - w / 2, rmses[0] + 0.22, f"{rmses[0]:.3f}", ha="center", va="bottom", fontsize=6.0, fontweight="bold", color="#1E293B")
        ax.text(x[-1] - w / 2, rmses[-1] + 0.22, f"{rmses[-1]:.3f}", ha="center", va="bottom", fontsize=6.0, fontweight="bold", color="#0F766E")

        ax.set_xticks(x)
        ax.set_xticklabels(names, rotation=28, ha="right", fontsize=7.0)
        ax.set_title(title, fontsize=8.8, fontweight="bold", pad=6)
        ax.grid(axis="y", linestyle=":", color="#CBD5E1", alpha=0.8)
        ax.set_axisbelow(True)
        clean_spines(ax)
        if rk == "room_a":
            ax.set_ylabel("3D Localization Error (m)", fontsize=8.2)
            from matplotlib.patches import Patch
            handles = [
                Patch(facecolor="#1E293B", edgecolor="#0F172A", lw=0.4, label="RMSE (Standard)"),
                Patch(facecolor="#94A3B8", edgecolor="#334155", lw=0.4, label="P95 Error (Standard)"),
                Patch(facecolor="#B91C1C", edgecolor="#0F172A", lw=0.4, label="Poor Topology RMSE"),
                Patch(facecolor="#0F766E", edgecolor="#0F172A", lw=0.4, label="Optimized (DE) RMSE"),
            ]
            ax.legend(handles=handles, loc="upper left", fontsize=6.5, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig2_strategy_benchmark_barchart.png", bbox_inches="tight", pad_inches=0.10, dpi=300)
    plt.close(fig)


def make_fig4_elbow(cache: dict):
    """Anchor network densification elbow curve with clean non-overlapping callouts."""
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.3))

    # Panel (a): Corner-Based RMSE vs N across Rooms A, B, C
    ax = axes[0]
    room_styles = [
        ("room_a", "Room A (10×10 m)", "#1D4ED8", "o"),
        ("room_b", "Room B (16×11 m)", "#0F766E", "s"),
        ("room_c", "Room C (17×11 m)", "#1E293B", "^"),
    ]
    for rk, lbl, col, mk in room_styles:
        pts = [r for r in cache["anchor_scaling"][rk] if r["strategy_name"] == "Corner-Based Placement"]
        pts.sort(key=lambda r: r["n_anchors"])
        ns = np.array([r["n_anchors"] for r in pts])
        ys = np.array([r["rmse"] for r in pts])
        ax.plot(ns, ys, color=col, marker=mk, lw=1.6, markersize=5.2, label=lbl)
        if rk == "room_c":
            theory = ys[0] * np.sqrt(ns[0] / ns)
            ax.plot(ns, theory, color="#64748B", ls=":", lw=1.3, label=r"Theoretical $\propto 1/\sqrt{N}$")
    ax.set_xticks([4, 5, 6, 8])
    ax.set_xlabel("Number of Anchors ($N$)", fontsize=8.2)
    ax.set_ylabel("3D RMSE (m)", fontsize=8.2)
    ax.set_title("(a) 3D RMSE vs. Anchor Count (Corner-Based)", fontsize=8.6, fontweight="bold", pad=6)
    ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)
    ax.legend(fontsize=6.8, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    clean_spines(ax)

    # Panel (b): P95 Error vs N in Room B across 3 strategies
    ax = axes[1]
    strat_styles = [
        ("Corner-Based Placement", "Corner-Based", "#1D4ED8", "o"),
        ("Wall-Based Placement", "Wall-Based", "#0F766E", "s"),
        ("Vertically Distributed Placement", "Vertically Distributed", "#B45309", "^"),
    ]
    for sn, lbl, col, mk in strat_styles:
        pts = [r for r in cache["anchor_scaling"]["room_b"] if r["strategy_name"] == sn]
        pts.sort(key=lambda r: r["n_anchors"])
        ns = np.array([r["n_anchors"] for r in pts])
        ys = np.array([r["p95_error"] for r in pts])
        ax.plot(ns, ys, color=col, marker=mk, lw=1.6, markersize=5.2, label=lbl)

    ax.annotate(
        "+1 anchor removes\nN=4 wall fragility",
        xy=(5, 0.36), xytext=(5.35, 0.72),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=6.6, color="#0F172A", ha="left",
        bbox=dict(boxstyle="round,pad=0.18", fc="#FFFFFF", ec="#CBD5E1", lw=0.5),
    )
    ax.annotate(
        "Diminishing returns\n(N = 6 to N = 8)",
        xy=(7.95, 0.21), xytext=(6.25, 0.50),
        arrowprops=dict(arrowstyle="->", color="#334155", lw=0.9),
        fontsize=6.6, color="#0F172A", ha="center",
        bbox=dict(boxstyle="round,pad=0.18", fc="#FFFFFF", ec="#CBD5E1", lw=0.5),
    )
    ax.set_xticks([4, 5, 6, 8])
    ax.set_xlabel("Number of Anchors ($N$)", fontsize=8.2)
    ax.set_ylabel(r"95th Percentile Error $P_{95}$ (m)", fontsize=8.2)
    ax.set_title(r"(b) $P_{95}$ Error vs. Anchor Count (Room B)", fontsize=8.6, fontweight="bold", pad=6)
    ax.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)
    ax.legend(fontsize=6.8, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    clean_spines(ax)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig4_anchor_count_elbow.png", bbox_inches="tight", pad_inches=0.10, dpi=300)
    plt.close(fig)


def make_fig8_ablation(cache: dict):
    """Leave-one-out ablation (fixes '8o7' -> 'N = 8 → 7') + sensitivity gradients."""
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.25))

    # Panel (a): Ablation
    ax = axes[0]
    abls = cache["ablation"]["ablations"]
    labels = [f"A{it['removed_anchor_idx'] + 1}" for it in abls]
    deltas = [it["delta_rmse"] for it in abls]
    cols = ["#1D4ED8" if d >= 0 else "#64748B" for d in deltas]
    bars = ax.bar(labels, deltas, color=cols, edgecolor="#0F172A", linewidth=0.5, width=0.68)
    ax.axhline(0, color="#1E293B", linewidth=0.8)
    for bar, d in zip(bars, deltas):
        y = d + 0.0012 if d >= 0 else d - 0.0015
        va = "bottom" if d >= 0 else "top"
        ax.text(bar.get_x() + bar.get_width() / 2, y, f"{d:+.3f}", ha="center", va=va, fontsize=6.3, color="#0F172A")
    ax.set_ylim(min(deltas) - 0.006, max(deltas) + 0.007)
    ax.set_xlabel(r"Omitted Anchor Node ($N = 8 \rightarrow 7$)", fontsize=8.2)
    ax.set_ylabel(r"Change in 3D RMSE ($\Delta$ m)", fontsize=8.2)
    ax.set_title(r"(a) Leave-One-Out Ablation ($\Delta$RMSE when Omitted)", fontsize=8.5, fontweight="bold", pad=6)
    ax.grid(axis="y", linestyle=":", color="#CBD5E1", alpha=0.8)
    ax.set_axisbelow(True)
    clean_spines(ax)

    # Panel (b): Sensitivity gradients
    ax = axes[1]
    sens = cache["sensitivity"]["anchor_sensitivities"]
    idxs = np.arange(len(sens))
    gx = [s["sensitivity"]["x"]["gradient"] for s in sens]
    gy = [s["sensitivity"]["y"]["gradient"] for s in sens]
    gz = [s["sensitivity"]["z"]["gradient"] for s in sens]
    w = 0.26
    ax.bar(idxs - w, gx, w, color="#1E293B", label=r"$\partial\,\mathrm{RMSE}/\partial x$")
    ax.bar(idxs, gy, w, color="#0F766E", label=r"$\partial\,\mathrm{RMSE}/\partial y$")
    ax.bar(idxs + w, gz, w, color="#B45309", label=r"$\partial\,\mathrm{RMSE}/\partial z$ (Vertical)")
    ax.axhline(0, color="#1E293B", linewidth=0.8)
    ax.set_xticks(idxs)
    ax.set_xticklabels([f"A{i+1}" for i in idxs], fontsize=7.5)
    ax.set_xlabel("Anchor Node Index", fontsize=8.2)
    ax.set_ylabel("Numerical Sensitivity Gradient", fontsize=8.2)
    ax.set_title(r"(b) Coordinate Perturbation Sensitivity ($\partial\,\mathrm{RMSE}/\partial \mathbf{a}_i$)", fontsize=8.5, fontweight="bold", pad=6)
    ax.set_ylim(-0.0108, 0.0076)
    ax.grid(axis="y", linestyle=":", color="#CBD5E1", alpha=0.8)
    ax.set_axisbelow(True)
    ax.legend(fontsize=6.5, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", loc="lower right")
    clean_spines(ax)

    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig8_ablation_and_sensitivity.png", bbox_inches="tight", pad_inches=0.10, dpi=300)
    plt.close(fig)


def make_fig_stagger_clean(nov: dict):
    """Restyled vertical stagger curve with proper math subscripts and clean borders."""
    rows = nov["vertical_stagger_sweep"]
    dz = np.array([r["delta_z_m"] for r in rows])
    vdop = np.array([r["mean_vdop"] for r in rows])
    rmse_z = np.array([r["rmse_z_m"] for r in rows]) * 100.0
    rmse_xy = np.array([r["rmse_xy_m"] for r in rows]) * 100.0

    fig, ax1 = plt.subplots(figsize=(6.9, 3.25))
    c1, c2 = "#0F766E", "#B91C1C"

    ln1 = ax1.plot(dz, rmse_z, color=c1, marker="o", lw=1.8, markersize=5, label="Vertical (Z) RMSE (cm)")
    ln2 = ax1.plot(dz, rmse_xy, color="#1D4ED8", marker="s", ls="--", lw=1.4, markersize=4.2, label="Horizontal (X–Y) RMSE (cm)")
    ax1.set_xlabel(r"Vertical Anchor Stagger $\Delta z = z_{\mathrm{high}} - z_{\mathrm{low}}$ (m)  [Room Height $H = 2.7432$ m]", fontsize=8.4)
    ax1.set_ylabel("Positioning RMSE (cm)", fontsize=8.4, color=c1)
    ax1.tick_params(labelsize=7.8)
    ax1.grid(True, linestyle=":", color="#CBD5E1", alpha=0.8)
    ax1.spines["top"].set_visible(False)

    ax2 = ax1.twinx()
    ln3 = ax2.plot(dz, vdop, color=c2, marker="^", ls="-.", lw=1.5, markersize=4.8, label="Mean VDOP (right axis)")
    ax2.set_ylabel("Mean Vertical Dilution of Precision (VDOP)", fontsize=8.4, color=c2)
    ax2.tick_params(labelsize=7.8, colors=c2)
    ax2.spines["top"].set_visible(False)

    ax1.axvline(1.0, color="#334155", ls=":", lw=1.15)
    ax1.text(1.04, max(rmse_z) * 0.78, "Minimum Practical\nStagger $\\Delta z \\approx 1.0$ m", fontsize=7.0, color="#0F172A", fontweight="bold")

    lns = ln1 + ln2 + ln3
    ax1.legend(lns, [l.get_label() for l in lns], loc="upper right", fontsize=7.2, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "fig_vertical_stagger_vdop.png", bbox_inches="tight", pad_inches=0.08, dpi=300)
    plt.close(fig)


def main():
    with open(CACHE_PATH, "rb") as f:
        cache = pickle.load(f)
    with open(NOV_PATH, "r", encoding="utf-8") as f:
        nov = json.load(f)
    make_fig1_rooms()
    make_fig2_strategy_bars(cache)
    make_fig4_elbow(cache)
    make_fig8_ablation(cache)
    make_fig_stagger_clean(nov)
    print("Restyled 5 figures cleanly into:", FIG_DIR)


if __name__ == "__main__":
    main()
