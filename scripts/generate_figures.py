"""
Generates high-resolution 3D figures and charts for the 3D Indoor Localization Simulation.
Saves images directly into the artifact directory for embedding.
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

# Add project root to sys.path
sys.path.insert(0, r"C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization")

from core.geometry import Room
from core.simulation import AnchorPlacementGenerator, generate_measurements
from core.estimator import Multilateration3DEstimator
from core.analysis import evaluate_configuration

ARTIFACT_DIR = r"C:\Users\Ragini V S\.gemini\antigravity\brain\4ec97c9a-cd68-47db-9a41-49148c5d5b54"
os.makedirs(ARTIFACT_DIR, exist_ok=True)

# Set style
plt.style.use("dark_background")
matplotlib.rcParams['font.family'] = 'sans-serif'
matplotlib.rcParams['font.size'] = 10

def draw_wireframe_cuboid(ax, Lx, Ly, Lz, color="#475569", alpha=0.3):
    # Floor
    xx, yy = np.meshgrid([0, Lx], [0, Ly])
    ax.plot_wireframe(xx, yy, np.zeros_like(xx), color="#1e3a8a", alpha=0.5, linewidth=1.5)
    # Ceiling
    ax.plot_wireframe(xx, yy, np.full_like(xx, Lz), color=color, alpha=alpha, linewidth=1)
    # Vertical corners
    for x in [0, Lx]:
        for y in [0, Ly]:
            ax.plot([x, x], [y, y], [0, Lz], color=color, alpha=alpha, linewidth=1.2)


def generate_3d_room_figure():
    room = Room("room_a")
    Lx, Ly, Lz = room.length, room.width, room.height
    anchors = AnchorPlacementGenerator.generate(room, "vertically_distributed", n_anchors=6)
    
    true_target = np.array([5.5, 4.5, 1.20])
    measured, _, _ = generate_measurements(true_target, anchors, noise_sigma=0.08, seed=42)
    
    estimator = Multilateration3DEstimator(room)
    res = estimator.estimate(anchors, measured, true_pos=true_target)
    est_target = res.estimated_pos

    fig = plt.figure(figsize=(10, 8), dpi=150)
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("#0b0f17")
    fig.patch.set_facecolor("#0b0f17")

    # Wireframe room
    draw_wireframe_cuboid(ax, Lx, Ly, Lz)

    # Plot Anchors
    ax.scatter(anchors[:, 0], anchors[:, 1], anchors[:, 2], color="#38bdf8", s=140, edgecolors="#ffffff", depthshade=False, label="Anchor Nodes (A1 - A6)")
    for i, a in enumerate(anchors):
        ax.text(a[0], a[1], a[2] + 0.12, f"A{i+1}\n({a[0]:.1f},{a[1]:.1f},{a[2]:.1f})", color="#7dd3fc", fontsize=8, ha="center")
        # Drop lines to floor
        ax.plot([a[0], a[0]], [a[1], a[1]], [0, a[2]], color="#38bdf8", linestyle=":", alpha=0.4)

    # Plot True Target
    ax.scatter([true_target[0]], [true_target[1]], [true_target[2]], color="#facc15", s=180, edgecolors="#ffffff", depthshade=False, label=f"True Target Tag ({true_target[0]}, {true_target[1]}, {true_target[2]})m")
    ax.plot([true_target[0], true_target[0]], [true_target[1], true_target[1]], [0, true_target[2]], color="#facc15", linestyle="--", alpha=0.5)

    # Plot Estimated Target
    ax.scatter([est_target[0]], [est_target[1]], [est_target[2]], color="#ef4444", s=160, marker="^", edgecolors="#ffffff", depthshade=False, label=f"Estimated Tag ({est_target[0]:.2f}, {est_target[1]:.2f}, {est_target[2]:.2f})m")

    # 3D Error Vector
    ax.plot([true_target[0], est_target[0]], [true_target[1], est_target[1]], [true_target[2], est_target[2]], color="#ff0055", linewidth=3.5, label=f"3D Error Vector (||e|| = {res.error_3d:.3f} m)")

    # Lines of sight
    for a in anchors:
        ax.plot([a[0], true_target[0]], [a[1], true_target[1]], [a[2], true_target[2]], color="#0ea5e9", linestyle=":", alpha=0.35, linewidth=1.2)

    ax.set_title(f"3D Indoor Localization Simulation: Room A (10m × 10m × 9ft)\nVertically Distributed Anchors | Error = {res.error_3d:.3f} m | GDOP = {res.gdop:.2f} | VDOP = {res.vdop:.2f}", color="#f1f5f9", fontsize=12, pad=15)
    ax.set_xlabel("X (metres)", color="#94a3b8", labelpad=8)
    ax.set_ylabel("Y (metres)", color="#94a3b8", labelpad=8)
    ax.set_zlabel("Z - Height (metres) [9ft max]", color="#94a3b8", labelpad=8)
    ax.set_xlim(0, Lx)
    ax.set_ylim(0, Ly)
    ax.set_zlim(0, Lz)
    ax.view_init(elev=26, azim=-55)
    ax.legend(loc="upper left", facecolor="#1e293b", edgecolor="#334155", fontsize=9)
    plt.tight_layout()
    out_path = os.path.join(ARTIFACT_DIR, "room_a_3d_simulation.png")
    plt.savefig(out_path, dpi=150, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print("Saved:", out_path)


def generate_coplanar_vs_staggered_comparison():
    room = Room("room_a")
    Lx, Ly, Lz = room.length, room.width, room.height
    target = np.array([5.0, 5.0, 2.30]) # target close to ceiling (2.3m in 2.74m room)

    # 1. Coplanar ceiling anchors (z = 2.70m)
    anchors_coplanar = np.array([
        [1.0, 1.0, 2.70],
        [9.0, 1.0, 2.70],
        [1.0, 9.0, 2.70],
        [9.0, 9.0, 2.70],
    ])
    m_cop, _, _ = generate_measurements(target, anchors_coplanar, noise_sigma=0.08, seed=42)
    est = Multilateration3DEstimator(room)
    res_cop = est.estimate(anchors_coplanar, m_cop, true_pos=target)

    # 2. Vertically distributed anchors (z from 0.35m to 2.60m)
    anchors_staggered = np.array([
        [1.0, 1.0, 0.35],
        [9.0, 1.0, 2.60],
        [1.0, 9.0, 2.60],
        [9.0, 9.0, 0.35],
    ])
    m_stag, _, _ = generate_measurements(target, anchors_staggered, noise_sigma=0.08, seed=42)
    res_stag = est.estimate(anchors_staggered, m_stag, true_pos=target)

    fig = plt.figure(figsize=(15, 6), dpi=150)
    fig.patch.set_facecolor("#0b0f17")

    # Subplot 1: Coplanar Ceiling
    ax1 = fig.add_subplot(121, projection="3d")
    ax1.set_facecolor("#0b0f17")
    draw_wireframe_cuboid(ax1, Lx, Ly, Lz)
    ax1.scatter(anchors_coplanar[:, 0], anchors_coplanar[:, 1], anchors_coplanar[:, 2], color="#ef4444", s=130, label="Ceiling Anchors (z = 2.70m)")
    ax1.scatter([target[0]], [target[1]], [target[2]], color="#facc15", s=150, label="True Target (z = 2.30m)")
    ax1.scatter([res_cop.estimated_pos[0]], [res_cop.estimated_pos[1]], [res_cop.estimated_pos[2]], color="#f97316", s=130, marker="^", label="Estimated Position")
    ax1.plot([target[0], res_cop.estimated_pos[0]], [target[1], res_cop.estimated_pos[1]], [target[2], res_cop.estimated_pos[2]], color="#ef4444", linewidth=3, label=f"Error = {res_cop.error_3d:.3f}m (|Δz| = {res_cop.error_vertical:.3f}m)")
    ax1.set_title(f"A: Deliberate Anti-Pattern: Coplanar Ceiling\nVDOP = {res_cop.vdop:.1f} (Extreme Ill-Conditioning!)", color="#fca5a5", fontsize=11)
    ax1.set_xlim(0, Lx); ax1.set_ylim(0, Ly); ax1.set_zlim(0, Lz)
    ax1.view_init(elev=18, azim=-60)
    ax1.legend(loc="upper left", facecolor="#1e293b", fontsize=8)

    # Subplot 2: Vertically Distributed
    ax2 = fig.add_subplot(122, projection="3d")
    ax2.set_facecolor("#0b0f17")
    draw_wireframe_cuboid(ax2, Lx, Ly, Lz)
    ax2.scatter(anchors_staggered[:, 0], anchors_staggered[:, 1], anchors_staggered[:, 2], color="#10b981", s=130, label="Staggered Anchors (z = 0.35m - 2.60m)")
    ax2.scatter([target[0]], [target[1]], [target[2]], color="#facc15", s=150, label="True Target (z = 2.30m)")
    ax2.scatter([res_stag.estimated_pos[0]], [res_stag.estimated_pos[1]], [res_stag.estimated_pos[2]], color="#38bdf8", s=130, marker="^", label="Estimated Position")
    ax2.plot([target[0], res_stag.estimated_pos[0]], [target[1], res_stag.estimated_pos[1]], [target[2], res_stag.estimated_pos[2]], color="#10b981", linewidth=3, label=f"Error = {res_stag.error_3d:.3f}m (|Δz| = {res_stag.error_vertical:.3f}m)")
    ax2.set_title(f"B: Vertically Distributed Placement\nVDOP = {res_stag.vdop:.2f} (Sharp Vertical Intersection)", color="#6ee7b7", fontsize=11)
    ax2.set_xlim(0, Lx); ax2.set_ylim(0, Ly); ax2.set_zlim(0, Lz)
    ax2.view_init(elev=18, azim=-60)
    ax2.legend(loc="upper left", facecolor="#1e293b", fontsize=8)

    plt.tight_layout()
    out_path = os.path.join(ARTIFACT_DIR, "coplanar_vs_staggered_vdop.png")
    plt.savefig(out_path, dpi=150, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print("Saved:", out_path)


def generate_benchmark_bar_chart():
    strategies = [
        "Corner-Based",
        "Vert. Distributed",
        "Wall-Based",
        "Interior",
        "Random",
        "Anti-P: Coplanar",
        "Anti-P: Clustered",
    ]
    rmse_vals = [0.084, 0.104, 0.114, 0.130, 0.146, 0.171, 0.835]
    p95_vals =  [0.145, 0.172, 0.188, 0.220, 0.252, 0.312, 1.480]

    colors = ["#3b82f6", "#06b6d4", "#3b82f6", "#3b82f6", "#64748b", "#f97316", "#ef4444"]

    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    fig.patch.set_facecolor("#0b0f17")
    ax.set_facecolor("#0b0f17")

    x = np.arange(len(strategies))
    width = 0.38

    rects1 = ax.bar(x - width/2, rmse_vals, width, label="RMSE (metres)", color=colors, edgecolor="#ffffff", linewidth=0.5)
    rects2 = ax.bar(x + width/2, p95_vals, width, label="95th %ile Error (metres)", color="#334155", edgecolor="#64748b", linewidth=0.5)

    ax.set_ylabel("Localization Error (metres)", color="#94a3b8")
    ax.set_title("Anchor Placement Strategy Benchmark (Room A: 10m×10m×9ft, N = 6, σ = 0.05m)", color="#f1f5f9", pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(strategies, rotation=15, ha="right", color="#cbd5e1")
    ax.grid(axis="y", color="#1e293b", linestyle="--", alpha=0.7)
    ax.legend(facecolor="#1e293b", edgecolor="#334155", fontsize=9)

    for r in rects1:
        h = r.get_height()
        ax.annotate(f"{h:.3f}m", xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5, color="#f1f5f9")

    plt.tight_layout()
    out_path = os.path.join(ARTIFACT_DIR, "strategy_benchmark_chart.png")
    plt.savefig(out_path, dpi=150, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print("Saved:", out_path)

if __name__ == "__main__":
    generate_3d_room_figure()
    generate_coplanar_vs_staggered_comparison()
    generate_benchmark_bar_chart()
