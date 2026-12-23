"""
Comprehensive Benchmark Script for the 3 Implemented Novelties + Dual-Log Public Dataset Validation.

Saves ALL exact, verified numerical outputs to:
    data/novelty_experiments.json

Experiments executed:
1. Dual-Log Public GitHub UWB Validation (AUVSL/UWB-Localization: complex_out.csv + long_out.csv = 3,442 frames)
   + Cross-Trajectory Physics-Guided Residual Corrector (zero data leakage: train on complex -> test on long, and vice versa).
2. Equal-NFE Multi-Seed Metaheuristic Benchmark (5 seeds, pop_size=20, max_iter=35, exact NFE=720 per run)
   across Rooms A, B, and C with realistic 3D concrete pillars / shelving / partitions (Ray-AABB NLOS):
     - Coplanar Ceiling (Anti-pattern baseline)
     - Corner-Based Staggered (Manual baseline)
     - Standalone DE (GDOP only)
     - Standalone PSO (GDOP only)
     - Hybrid A-DEPSO (GDOP only) -- Ablation isolating Novelty 1
     - Proposed Hybrid A-DEPSO + COF-GDOP -- Full Novelty 1 + Novelty 2
   Reports mean convergence curves, GDOP/VDOP, NLOS blockage %, wall-mount feasibility penalty,
   3D/XY/Z RMSE, P95, and paired Wilcoxon signed-rank tests + Cohen's d.
3. Vertical Stagger Threshold Sweep (delta_z from 0.00 m coplanar to 2.24 m full stagger)
   quantifying the exact minimum stagger needed to break the Coplanar Ceiling Trap without extra sensors.
4. Stage-1 NLLS vs. Stage-2 Physics-Guided Residual Corrector (Novelty 3) in Low-Ceiling Obstructed Room A.
"""

import csv
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.geometry import Room
from core.estimator import Multilateration3DEstimator
from core.simulation import AnchorPlacementGenerator
from core.obstacles import (
    ObstacleBox,
    get_room_obstacles,
    compute_nlos_matrix,
    sample_obstacle_free_targets,
    generate_nlos_measurements,
    anchor_mounting_penalty,
)
from core.optimizer import AnchorOptimizer
from core.corrector import extract_physics_features, PhysicsGuidedResidualCorrector


def paired_wilcoxon(base: np.ndarray, cand: np.ndarray) -> dict:
    """Computes paired Wilcoxon signed-rank test + Cohen's d (cand - base; negative = cand better)."""
    diff = cand - base
    mean_diff = float(np.mean(diff))
    pct = float((mean_diff / (np.mean(base) + 1e-12)) * 100.0)
    sd = float(np.std(diff, ddof=1))
    cohens_d = float(mean_diff / sd) if sd > 1e-12 else 0.0
    if np.allclose(diff, 0.0):
        w_stat, p_val = 0.0, 1.0
    else:
        res = stats.wilcoxon(cand, base, alternative="two-sided")
        w_stat, p_val = float(res.statistic), float(res.pvalue)
    return {
        "mean_diff_m": round(mean_diff, 4),
        "pct_change": round(pct, 2),
        "wilcoxon_w": round(w_stat, 1),
        "wilcoxon_p": round(p_val, 6),
        "cohens_d": round(cohens_d, 3),
        "significant_005": bool(p_val < 0.05),
    }


def load_auvsl_log(csv_path: Path, room: Room) -> dict:
    """Parses an AUVSL/UWB-Localization CSV log and runs Stage-1 LLS+TRF estimation."""
    est = Multilateration3DEstimator(room)
    gt_times, gt_pos, uwb_rows = [], [], []
    with open(csv_path, "r", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row:
                continue
            dtype = int(row[0])
            if dtype == 0:
                gt_pos.append([float(row[1]), float(row[2]), float(row[3]), float(row[5])])
                gt_times.append(int(row[7]))
            elif dtype == 3:
                uwb_rows.append((
                    int(row[8]),
                    float(row[1]),
                    [float(row[2]), float(row[3]), float(row[4])],
                    [float(row[5]), float(row[6]), float(row[7])],
                ))

    gt_times = np.array(gt_times)
    gt_pos = np.array(gt_pos)
    anchors = sorted(list(set(tuple(r[2]) for r in uwb_rows)))

    # Group UWB readings into 50 ms measurement bursts (>= 4 unique anchors)
    frames = []
    cur_frame, frame_start_t = {}, None
    for t, dist, anc, toff in uwb_rows:
        if frame_start_t is None or (t - frame_start_t) > 50_000_000:
            if len(cur_frame) >= 4:
                frames.append((frame_start_t, cur_frame))
            cur_frame, frame_start_t = {}, t
        cur_frame[tuple(anc)] = (dist, toff, t)

    est_positions, true_positions, dists_all, resids_all = [], [], [], []
    gdops, hdops, vdops, range_resids = [], [], [], []
    e3, exy, ez = [], [], []

    anc_order = [tuple(a) for a in anchors]
    for t0, fdict in frames:
        idx = min(int(np.searchsorted(gt_times, t0)), len(gt_times) - 1)
        px, py, pz, yaw = gt_pos[idx]
        # Preserve canonical anchor order so feature columns stay aligned across logs
        aa = np.array([a for a in anc_order if a in fdict], dtype=np.float64)
        dd = np.array([fdict[a][0] for a in anc_order if a in fdict], dtype=np.float64)
        tp = np.array([px, py, pz + 0.184], dtype=np.float64)

        for a, d in zip(aa, dd):
            ox, oy, oz = fdict[tuple(a)][1]
            rx = px + ox * np.cos(yaw) - oy * np.sin(yaw)
            ry = py + ox * np.sin(yaw) + oy * np.cos(yaw)
            rz = pz + oz
            range_resids.append(d - np.linalg.norm(np.array([rx, ry, rz]) - a))

        r = est.estimate(aa, dd, true_pos=tp, enforce_bounds=False)
        est_positions.append(r.estimated_pos)
        true_positions.append(tp)
        dists_all.append(dd)
        resids_all.append(r.residuals)
        gdops.append(r.gdop)
        hdops.append(r.hdop)
        vdops.append(r.vdop)
        e3.append(r.error_3d)
        exy.append(r.error_horizontal)
        ez.append(r.error_vertical)

    est_positions = np.array(est_positions)
    true_positions = np.array(true_positions)
    dists_all = np.array(dists_all)
    resids_all = np.array(resids_all)
    gdops, hdops, vdops = np.array(gdops), np.array(hdops), np.array(vdops)
    e3, exy, ez = np.array(e3), np.array(exy), np.array(ez)
    range_sigma = float(np.std(range_resids))
    range_bias = float(np.mean(range_resids))

    # Matched simulator run with identical anchor constellation & measured noise sigma
    rng = np.random.default_rng(42)
    sim_anc = np.array(anchors, dtype=np.float64)
    s3, sxy, sz = [], [], []
    for tp in true_positions:
        td = np.linalg.norm(sim_anc - tp, axis=1)
        nd = np.maximum(0.01, td + rng.normal(0.0, range_sigma, size=len(sim_anc)))
        sr = est.estimate(sim_anc, nd, true_pos=tp, enforce_bounds=False)
        s3.append(sr.error_3d)
        sxy.append(sr.error_horizontal)
        sz.append(sr.error_vertical)
    s3, sxy, sz = np.array(s3), np.array(sxy), np.array(sz)

    return {
        "n_anchors": len(anchors),
        "n_frames": len(frames),
        "anchors": [list(a) for a in anchors],
        "range_bias_m": round(range_bias, 4),
        "range_sigma_m": round(range_sigma, 4),
        "public_metrics": {
            "mean_3d_m": round(float(np.mean(e3)), 4),
            "rmse_3d_m": round(float(np.sqrt(np.mean(e3 ** 2))), 4),
            "p95_3d_m": round(float(np.percentile(e3, 95)), 4),
            "mean_xy_m": round(float(np.mean(exy)), 4),
            "rmse_xy_m": round(float(np.sqrt(np.mean(exy ** 2))), 4),
            "mean_z_m": round(float(np.mean(ez)), 4),
            "rmse_z_m": round(float(np.sqrt(np.mean(ez ** 2))), 4),
            "mean_gdop": round(float(np.mean(gdops)), 2),
            "mean_vdop": round(float(np.mean(vdops)), 2),
        },
        "sim_matched_metrics": {
            "mean_3d_m": round(float(np.mean(s3)), 4),
            "rmse_3d_m": round(float(np.sqrt(np.mean(s3 ** 2))), 4),
            "p95_3d_m": round(float(np.percentile(s3, 95)), 4),
            "mean_xy_m": round(float(np.mean(sxy)), 4),
            "rmse_xy_m": round(float(np.sqrt(np.mean(sxy ** 2))), 4),
            "mean_z_m": round(float(np.mean(sz)), 4),
            "rmse_z_m": round(float(np.sqrt(np.mean(sz ** 2))), 4),
        },
        "_arrays": {
            "est_pos": est_positions,
            "true_pos": true_positions,
            "dists": dists_all,
            "resids": resids_all,
            "gdop": gdops,
            "hdop": hdops,
            "vdop": vdops,
            "err_3d": e3,
            "err_xy": exy,
            "err_z": ez,
        },
    }


def evaluate_nlos_layout(
    room: Room,
    anchors: np.ndarray,
    targets: np.ndarray,
    obstacles: List[ObstacleBox],
    noise_sigma: float = 0.05,
    seed: int = 999,
) -> dict:
    """Evaluates a layout under realistic LOS + ray-AABB NLOS ranging bias."""
    est = Multilateration3DEstimator(room)
    rng = np.random.default_rng(seed)
    e3, exy, ez, gdops, vdops, nlos_counts = [], [], [], [], [], []
    est_pos_list, dists_list, resids_list = [], [], []
    for t in targets:
        measured, flags = generate_nlos_measurements(anchors, t, obstacles, noise_sigma=noise_sigma, rng=rng)
        res = est.estimate(anchors, measured, true_pos=t, enforce_bounds=True)
        e3.append(res.error_3d)
        exy.append(res.error_horizontal)
        ez.append(res.error_vertical)
        gdops.append(min(res.gdop, 100.0) if np.isfinite(res.gdop) else 100.0)
        vdops.append(min(res.vdop, 100.0) if np.isfinite(res.vdop) else 100.0)
        nlos_counts.append(int(np.sum(flags)))
        est_pos_list.append(res.estimated_pos)
        dists_list.append(measured)
        resids_list.append(res.residuals)

    e3, exy, ez = np.array(e3), np.array(exy), np.array(ez)
    gdops, vdops = np.array(gdops), np.array(vdops)
    nlos_frac = float(np.sum(nlos_counts) / (len(targets) * len(anchors)) * 100.0)
    mount_pen = anchor_mounting_penalty(anchors, room, wall_tolerance_m=0.50)

    return {
        "mean_3d": float(np.mean(e3)),
        "rmse_3d": float(np.sqrt(np.mean(e3 ** 2))),
        "p95_3d": float(np.percentile(e3, 95)),
        "max_3d": float(np.max(e3)),
        "rmse_xy": float(np.sqrt(np.mean(exy ** 2))),
        "rmse_z": float(np.sqrt(np.mean(ez ** 2))),
        "mean_gdop": float(np.mean(gdops)),
        "mean_vdop": float(np.mean(vdops)),
        "nlos_blocked_pct": nlos_frac,
        "mount_penalty_m": float(mount_pen),
        "_err_3d": e3,
        "_err_z": ez,
        "_est_pos": np.array(est_pos_list),
        "_dists": np.array(dists_list),
        "_resids": np.array(resids_list),
        "_gdop": gdops,
        "_vdop": vdops,
        "_hdop": np.sqrt(np.maximum(0.0, gdops ** 2 - vdops ** 2)),
        "_nlos_counts": np.array(nlos_counts),
    }


def main():
    t_start = time.time()
    print("=== [1/4] Dual-Log Public GitHub Dataset Validation & Cross-Trajectory Corrector ===")
    bench_room = Room("custom", custom_length=40.0, custom_width=40.0)
    log_c = load_auvsl_log(REPO_ROOT / "data" / "auvsl_uwb_complex.csv", bench_room)
    log_l = load_auvsl_log(REPO_ROOT / "data" / "auvsl_uwb_long.csv", bench_room)

    # Cross-trajectory Physics-Guided Residual Corrector (zero data leakage!)
    def run_transfer(train_log, test_log):
        tr, te = train_log["_arrays"], test_log["_arrays"]
        X_tr = extract_physics_features(tr["est_pos"], tr["dists"], tr["resids"], tr["gdop"], tr["hdop"], tr["vdop"])
        X_te = extract_physics_features(te["est_pos"], te["dists"], te["resids"], te["gdop"], te["hdop"], te["vdop"])
        err_tr = tr["est_pos"] - tr["true_pos"]
        corr = PhysicsGuidedResidualCorrector(n_centers=40, gamma=0.05, ridge_alpha=5.0, seed=42)
        corr.fit(X_tr, err_tr)
        # Apply Z-only physics correction (preserves accurate horizontal Stage-1 estimate)
        p_corr = corr.correct(te["est_pos"], X_te, correct_z_only=True)
        evec = p_corr - te["true_pos"]
        e3_c = np.linalg.norm(evec, axis=1)
        ez_c = np.abs(evec[:, 2])
        exy_c = np.linalg.norm(evec[:, :2], axis=1)
        return {
            "stage1_rmse_3d_m": round(float(np.sqrt(np.mean(te["err_3d"] ** 2))), 4),
            "corrected_rmse_3d_m": round(float(np.sqrt(np.mean(e3_c ** 2))), 4),
            "stage1_rmse_z_m": round(float(np.sqrt(np.mean(te["err_z"] ** 2))), 4),
            "corrected_rmse_z_m": round(float(np.sqrt(np.mean(ez_c ** 2))), 4),
            "stage1_mean_z_m": round(float(np.mean(te["err_z"])), 4),
            "corrected_mean_z_m": round(float(np.mean(ez_c)), 4),
            "corrected_rmse_xy_m": round(float(np.sqrt(np.mean(exy_c ** 2))), 4),
            "wilcoxon_3d": paired_wilcoxon(te["err_3d"], e3_c),
            "wilcoxon_z": paired_wilcoxon(te["err_z"], ez_c),
        }

    transfer_c_to_l = run_transfer(log_c, log_l)
    transfer_l_to_c = run_transfer(log_l, log_c)
    print("  complex->long Z RMSE:", transfer_c_to_l["stage1_rmse_z_m"], "->", transfer_c_to_l["corrected_rmse_z_m"])
    print("  long->complex Z RMSE:", transfer_l_to_c["stage1_rmse_z_m"], "->", transfer_l_to_c["corrected_rmse_z_m"])

    # Clean internal numpy arrays before JSON dump
    public_validation = {
        "complex_out": {k: v for k, v in log_c.items() if k != "_arrays"},
        "long_out": {k: v for k, v in log_l.items() if k != "_arrays"},
        "total_frames": log_c["n_frames"] + log_l["n_frames"],
        "cross_trajectory_corrector": {
            "train_complex_test_long": transfer_c_to_l,
            "train_long_test_complex": transfer_l_to_c,
        },
    }

    print("=== [2/4] Equal-NFE Multi-Seed Benchmark: DE vs. PSO vs. Hybrid A-DEPSO vs. A-DEPSO+COF-GDOP ===")
    seeds = [11, 22, 33, 44, 55]
    pop_size = 20
    max_iter = 35
    n_anchors = 8
    noise_sigma = 0.05

    room_benchmarks = {}
    room_a_details = {}

    for preset_id in ["room_a", "room_b", "room_c"]:
        room = Room(preset_id)
        obstacles = get_room_obstacles(room)
        # Filter training targets outside obstacles
        raw_grid = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.45)
        train_targets = np.array([p for p in raw_grid if not any(o.contains_point(p, 0.12) for o in obstacles)])
        val_targets = sample_obstacle_free_targets(room, obstacles, n_targets=60, seed=2026)

        opt = AnchorOptimizer(room, n_anchors=n_anchors)
        gdop_only_fn = lambda x: opt.evaluate_gdop_objective(x, train_targets)
        cof_fn = lambda x: opt.evaluate_cof_gdop_objective(
            x, train_targets, obstacles=obstacles,
            lambda_vdop=0.65, lambda_p95=0.25, lambda_nlos=4.0, lambda_mount=0.50,
        )

        # Static baselines
        ceil_anc = AnchorPlacementGenerator.generate(room, "deliberate_coplanar", n_anchors=n_anchors, seed=42)
        corner_anc = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=n_anchors, seed=42)
        ceil_eval = evaluate_nlos_layout(room, ceil_anc, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)
        corner_eval = evaluate_nlos_layout(room, corner_anc, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)

        algos = {
            "de_gdop": [],
            "pso_gdop": [],
            "depso_gdop": [],
            "depso_cof": [],
        }
        conv_curves = {k: [] for k in algos}
        best_anchors_store = {}
        best_obj_store = {k: float("inf") for k in algos}

        for s in seeds:
            # 1. Standalone DE (GDOP only)
            a_de, f_de, m_de = opt.optimize_de_cost(gdop_only_fn, pop_size=pop_size, max_iter=max_iter, seed=s)
            e_de = evaluate_nlos_layout(room, a_de, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)
            algos["de_gdop"].append((f_de, m_de["function_evaluations"], e_de))
            conv_curves["de_gdop"].append(m_de["convergence_history"])

            # 2. Standalone PSO (GDOP only)
            a_pso, f_pso, m_pso = opt.optimize_particle_swarm_cost(gdop_only_fn, pop_size=pop_size, max_iter=max_iter, seed=s)
            e_pso = evaluate_nlos_layout(room, a_pso, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)
            algos["pso_gdop"].append((f_pso, m_pso["function_evaluations"], e_pso))
            conv_curves["pso_gdop"].append(m_pso["convergence_history"])

            # 3. Hybrid A-DEPSO (GDOP only — Ablation isolating Novelty 1!)
            a_dp, f_dp, m_dp = opt.optimize_hybrid_depso(
                training_targets=train_targets, cost_fn=gdop_only_fn,
                pop_size=pop_size, max_iter=max_iter, seed=s,
            )
            e_dp = evaluate_nlos_layout(room, a_dp, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)
            algos["depso_gdop"].append((f_dp, m_dp["function_evaluations"], e_dp))
            conv_curves["depso_gdop"].append(m_dp["convergence_history"])

            # 4. Proposed Hybrid A-DEPSO + COF-GDOP (Novelty 1 + Novelty 2!)
            a_cof, f_cof, m_cof = opt.optimize_hybrid_depso(
                training_targets=train_targets, obstacles=obstacles, cost_fn=cof_fn,
                pop_size=pop_size, max_iter=max_iter, seed=s,
            )
            e_cof = evaluate_nlos_layout(room, a_cof, val_targets, obstacles, noise_sigma=noise_sigma, seed=777)
            algos["depso_cof"].append((f_cof, m_cof["function_evaluations"], e_cof))
            conv_curves["depso_cof"].append(m_cof["convergence_history"])

            for key, anc, sc in [("de_gdop", a_de, f_de), ("pso_gdop", a_pso, f_pso), ("depso_gdop", a_dp, f_dp), ("depso_cof", a_cof, f_cof)]:
                if sc < best_obj_store[key]:
                    best_obj_store[key] = sc
                    best_anchors_store[key] = anc

        def summarize_eval(ev: dict) -> dict:
            return {k: round(v, 4) for k, v in ev.items() if not k.startswith("_")}

        def summarize_runs(run_list):
            objs = [x[0] for x in run_list]
            nfes = [x[1] for x in run_list]
            evs = [x[2] for x in run_list]
            return {
                "nfe_per_run": int(np.mean(nfes)),
                "obj_mean": round(float(np.mean(objs)), 4),
                "obj_std": round(float(np.std(objs, ddof=1)), 4),
                "obj_best": round(float(np.min(objs)), 4),
                "rmse_3d_mean": round(float(np.mean([e["rmse_3d"] for e in evs])), 4),
                "rmse_3d_std": round(float(np.std([e["rmse_3d"] for e in evs], ddof=1)), 4),
                "mean_3d": round(float(np.mean([e["mean_3d"] for e in evs])), 4),
                "p95_3d": round(float(np.mean([e["p95_3d"] for e in evs])), 4),
                "rmse_xy": round(float(np.mean([e["rmse_xy"] for e in evs])), 4),
                "rmse_z": round(float(np.mean([e["rmse_z"] for e in evs])), 4),
                "mean_gdop": round(float(np.mean([e["mean_gdop"] for e in evs])), 3),
                "mean_vdop": round(float(np.mean([e["mean_vdop"] for e in evs])), 3),
                "nlos_blocked_pct": round(float(np.mean([e["nlos_blocked_pct"] for e in evs])), 2),
                "mount_penalty_m": round(float(np.mean([e["mount_penalty_m"] for e in evs])), 3),
            }

        # Best-seed paired Wilcoxon comparisons against Proposed A-DEPSO + COF-GDOP
        err_cof_avg = np.mean([x[2]["_err_3d"] for x in algos["depso_cof"]], axis=0)
        err_de_avg = np.mean([x[2]["_err_3d"] for x in algos["de_gdop"]], axis=0)
        err_pso_avg = np.mean([x[2]["_err_3d"] for x in algos["pso_gdop"]], axis=0)
        err_dp_avg = np.mean([x[2]["_err_3d"] for x in algos["depso_gdop"]], axis=0)

        room_benchmarks[preset_id] = {
            "room_name": room.name,
            "dimensions": [room.length, room.width, round(room.height, 4)],
            "n_obstacles": len(obstacles),
            "obstacles": [o.to_dict() for o in obstacles],
            "n_train_targets": len(train_targets),
            "n_val_targets": len(val_targets),
            "coplanar_ceiling": summarize_eval(ceil_eval),
            "corner_staggered": summarize_eval(corner_eval),
            "de_gdop": summarize_runs(algos["de_gdop"]),
            "pso_gdop": summarize_runs(algos["pso_gdop"]),
            "depso_gdop": summarize_runs(algos["depso_gdop"]),
            "depso_cof": summarize_runs(algos["depso_cof"]),
            "convergence_mean": {
                k: [round(float(v), 4) for v in np.mean(conv_curves[k], axis=0)]
                for k in conv_curves
            },
            "wilcoxon_cof_vs": {
                "coplanar_ceiling": paired_wilcoxon(ceil_eval["_err_3d"], err_cof_avg),
                "corner_staggered": paired_wilcoxon(corner_eval["_err_3d"], err_cof_avg),
                "de_gdop": paired_wilcoxon(err_de_avg, err_cof_avg),
                "pso_gdop": paired_wilcoxon(err_pso_avg, err_cof_avg),
                "depso_gdop": paired_wilcoxon(err_dp_avg, err_cof_avg),
            },
            "best_anchors_cof": [[round(float(v), 3) for v in a] for a in best_anchors_store["depso_cof"]],
            "best_anchors_de": [[round(float(v), 3) for v in a] for a in best_anchors_store["de_gdop"]],
            "corner_anchors": [[round(float(v), 3) for v in a] for a in corner_anc],
        }
        rb = room_benchmarks[preset_id]
        print(
            f"  {preset_id}: Corner RMSE={rb['corner_staggered']['rmse_3d']:.3f}m | "
            f"DE={rb['de_gdop']['rmse_3d_mean']:.3f}m | PSO={rb['pso_gdop']['rmse_3d_mean']:.3f}m | "
            f"A-DEPSO(GDOP)={rb['depso_gdop']['rmse_3d_mean']:.3f}m | "
            f"A-DEPSO+COF={rb['depso_cof']['rmse_3d_mean']:.3f}m "
            f"(NLOS {rb['corner_staggered']['nlos_blocked_pct']:.1f}% -> {rb['depso_cof']['nlos_blocked_pct']:.1f}%, "
            f"p_vs_corner={rb['wilcoxon_cof_vs']['corner_staggered']['wilcoxon_p']:.5f})"
        )

        if preset_id == "room_a":
            room_a_details["obstacles"] = obstacles
            room_a_details["best_cof_anchors"] = best_anchors_store["depso_cof"]
            room_a_details["corner_anchors"] = corner_anc
            room_a_details["ceil_anchors"] = ceil_anc

    print("=== [3/4] Vertical Stagger Threshold Sweep (delta_z = 0.00 m -> 2.24 m) ===")
    room_a = Room("room_a")
    est_a = Multilateration3DEstimator(room_a)
    val_open = room_a.sample_uniform_targets(n_samples=60, seed=555)
    z_top = room_a.height - 0.15
    staggers = [0.0, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.24]
    stagger_results = []
    for dz in staggers:
        z_low = max(0.20, z_top - dz)
        anc = np.array([
            [0.3, 0.3, z_low],
            [9.7, 0.3, z_top],
            [0.3, 9.7, z_top],
            [9.7, 9.7, z_low],
            [0.3, 0.3, z_top],
            [9.7, 0.3, z_low],
            [0.3, 9.7, z_low],
            [9.7, 9.7, z_top],
        ], dtype=np.float64)
        rng = np.random.default_rng(101)
        e3, exy, ez, gdops, vdops = [], [], [], [], []
        for t in val_open:
            d_true = np.linalg.norm(anc - t, axis=1)
            d_meas = np.maximum(0.01, d_true + rng.normal(0.0, 0.05, size=len(anc)))
            r = est_a.estimate(anc, d_meas, true_pos=t, enforce_bounds=True)
            e3.append(r.error_3d); exy.append(r.error_horizontal); ez.append(r.error_vertical)
            gdops.append(min(r.gdop, 100.0) if np.isfinite(r.gdop) else 100.0)
            vdops.append(min(r.vdop, 100.0) if np.isfinite(r.vdop) else 100.0)
        stagger_results.append({
            "delta_z_m": round(float(dz), 2),
            "z_low_m": round(float(z_low), 2),
            "z_high_m": round(float(z_top), 2),
            "rmse_3d_m": round(float(np.sqrt(np.mean(np.square(e3)))), 4),
            "rmse_xy_m": round(float(np.sqrt(np.mean(np.square(exy)))), 4),
            "rmse_z_m": round(float(np.sqrt(np.mean(np.square(ez)))), 4),
            "mean_gdop": round(float(np.mean(gdops)), 3),
            "mean_vdop": round(float(np.mean(vdops)), 3),
        })
        print(f"  dz={dz:.2f}m -> RMSE_3D={stagger_results[-1]['rmse_3d_m']:.4f}m, RMSE_Z={stagger_results[-1]['rmse_z_m']:.4f}m, VDOP={stagger_results[-1]['mean_vdop']:.2f}")

    print("=== [4/4] Novelty 3: Physics-Guided Residual Corrector in Obstructed Low-Ceiling Room A ===")
    obs_a = room_a_details["obstacles"]
    tr_pts = sample_obstacle_free_targets(room_a, obs_a, n_targets=300, seed=3001)
    te_pts = sample_obstacle_free_targets(room_a, obs_a, n_targets=120, seed=3002)

    corrector_results = {}
    for label, anc in [
        ("coplanar_ceiling", room_a_details["ceil_anchors"]),
        ("corner_staggered", room_a_details["corner_anchors"]),
        ("depso_cof", room_a_details["best_cof_anchors"]),
    ]:
        ev_tr = evaluate_nlos_layout(room_a, anc, tr_pts, obs_a, noise_sigma=0.05, seed=4001)
        ev_te = evaluate_nlos_layout(room_a, anc, te_pts, obs_a, noise_sigma=0.05, seed=4002)

        X_tr = extract_physics_features(
            ev_tr["_est_pos"], ev_tr["_dists"], ev_tr["_resids"],
            ev_tr["_gdop"], ev_tr["_hdop"], ev_tr["_vdop"], ev_tr["_nlos_counts"],
        )
        X_te = extract_physics_features(
            ev_te["_est_pos"], ev_te["_dists"], ev_te["_resids"],
            ev_te["_gdop"], ev_te["_hdop"], ev_te["_vdop"], ev_te["_nlos_counts"],
        )
        err_tr = ev_tr["_est_pos"] - tr_pts
        corr = PhysicsGuidedResidualCorrector(n_centers=45, gamma=0.06, ridge_alpha=2.0, seed=42)
        corr.fit(X_tr, err_tr)
        bounds = ((0.0, room_a.length), (0.0, room_a.width), (0.0, room_a.height))
        p_corr = corr.correct(ev_te["_est_pos"], X_te, bounds=bounds, correct_z_only=False)
        evec = p_corr - te_pts
        e3_c = np.linalg.norm(evec, axis=1)
        exy_c = np.linalg.norm(evec[:, :2], axis=1)
        ez_c = np.abs(evec[:, 2])

        corrector_results[label] = {
            "stage1_rmse_3d": round(ev_te["rmse_3d"], 4),
            "stage2_rmse_3d": round(float(np.sqrt(np.mean(e3_c ** 2))), 4),
            "stage1_p95_3d": round(ev_te["p95_3d"], 4),
            "stage2_p95_3d": round(float(np.percentile(e3_c, 95)), 4),
            "stage1_rmse_xy": round(ev_te["rmse_xy"], 4),
            "stage2_rmse_xy": round(float(np.sqrt(np.mean(exy_c ** 2))), 4),
            "stage1_rmse_z": round(ev_te["rmse_z"], 4),
            "stage2_rmse_z": round(float(np.sqrt(np.mean(ez_c ** 2))), 4),
            "wilcoxon_3d": paired_wilcoxon(ev_te["_err_3d"], e3_c),
            "wilcoxon_z": paired_wilcoxon(ev_te["_err_z"], ez_c),
        }
        cr = corrector_results[label]
        print(f"  {label}: 3D RMSE {cr['stage1_rmse_3d']:.4f} -> {cr['stage2_rmse_3d']:.4f} m | Z RMSE {cr['stage1_rmse_z']:.4f} -> {cr['stage2_rmse_z']:.4f} m (p={cr['wilcoxon_3d']['wilcoxon_p']:.5f})")

    out = {
        "metadata": {
            "n_seeds": len(seeds),
            "seeds": seeds,
            "pop_size": pop_size,
            "max_iter": max_iter,
            "n_anchors": n_anchors,
            "noise_sigma_m": noise_sigma,
            "runtime_seconds": round(time.time() - t_start, 2),
        },
        "public_validation": public_validation,
        "room_benchmarks_nlos": room_benchmarks,
        "vertical_stagger_sweep": stagger_results,
        "corrector_room_a_nlos": corrector_results,
    }

    out_path = REPO_ROOT / "data" / "novelty_experiments.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nDONE in {out['metadata']['runtime_seconds']}s -> Saved {out_path}")


if __name__ == "__main__":
    main()
