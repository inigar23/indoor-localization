"""
Revised, Peer-Review-Hardened Experiments (Zero Leakage, Fair 2x3 Ablation, Noise Crossover, Multi-Room Stage-2):
  1. Keeps verified dual-log AUVSL/UWB-Localization validation (3,442 frames; zero n_NLOS feature).
  2. Fair 2x3 Equal-NFE Ablation (NFE = 720, 5 seeds {11,22,33,44,55}, Rooms A/B/C):
       - Static baselines: Coplanar Ceiling (z = 2.70 m, valid ceiling mount!) & Corner Staggered
       - Standalone DE   x {GDOP, COF-GDOP}
       - Standalone PSO  x {GDOP, COF-GDOP}
       - Hybrid A-DEPSO  x {GDOP, COF-GDOP}
     Plus paired Wilcoxon tests + Cohen's d for EVERY key pairwise claim:
       - Optimizer effect on SAME objective: A-DEPSO+COF vs DE+COF, A-DEPSO+COF vs PSO+COF
       - Objective effect on SAME optimizer: DE+COF vs DE+GDOP, PSO+COF vs PSO+GDOP, A-DEPSO+COF vs A-DEPSO+GDOP
       - vs Baselines: Best COF vs Corner Staggered, Best COF vs Coplanar Ceiling
  3. Noise-Regime Crossover Sweep (sigma = 0.05, 0.10, 0.15, 0.19 m matching real DW1000/MDEK1001 logs)
     comparing Coplanar Ceiling vs Corner Staggered vs Best Wall-Mountable COF-GDOP across Rooms A/B/C.
  4. Vertical Stagger Threshold Sweep (delta_z = 0.00 -> 2.24 m) at both sigma = 0.05 m AND sigma = 0.15 m.
  5. Strictly Leak-Free Stage-2 Physics-Guided Residual Bias Corrector (15 runtime Stage-1 features ONLY,
     NO ground-truth n_NLOS!) across ALL THREE rooms (A, B, C) for Coplanar, Corner, DE+COF, and A-DEPSO+COF,
     PLUS Cross-Room Generalization (Train on Rooms B+C -> Test on unseen Room A!).

Saves all outputs to data/revised_experiments.json
"""

import json
import sys
import time
from pathlib import Path
from typing import Dict, List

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
    sample_obstacle_free_targets,
    generate_nlos_measurements,
    anchor_mounting_penalty,
)
from core.optimizer import AnchorOptimizer
from core.corrector import extract_physics_features, PhysicsGuidedResidualCorrector


def paired_wilcoxon(base: np.ndarray, cand: np.ndarray) -> dict:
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


def evaluate_nlos_layout(
    room: Room,
    anchors: np.ndarray,
    targets: np.ndarray,
    obstacles: List[ObstacleBox],
    noise_sigma: float = 0.05,
    seed: int = 777,
) -> dict:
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
        "wall_mount_penalty_m": float(mount_pen),
        "_err_3d": e3,
        "_err_z": ez,
        "_est_pos": np.array(est_pos_list),
        "_dists": np.array(dists_list),
        "_resids": np.array(resids_list),
        "_gdop": gdops,
        "_vdop": vdops,
        "_hdop": np.sqrt(np.maximum(0.0, gdops ** 2 - vdops ** 2)),
    }


def summarize_eval(ev: dict) -> dict:
    return {k: round(v, 4) for k, v in ev.items() if not k.startswith("_")}


def summarize_runs(run_list) -> dict:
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
        "wall_mount_penalty_m": round(float(np.mean([e["wall_mount_penalty_m"] for e in evs])), 3),
    }


def main():
    t0 = time.time()
    # Reuse verified public validation from novelty_experiments.json (zero n_NLOS leakage!)
    orig = json.load(open(REPO_ROOT / "data" / "novelty_experiments.json", "r", encoding="utf-8"))
    public_validation = orig["public_validation"]

    seeds = [11, 22, 33, 44, 55]
    pop_size = 20
    max_iter = 35
    n_anchors = 8
    noise_sigma_base = 0.05

    print("=== [1/4] Fair 2x3 Equal-NFE Ablation (NFE = 720, 5 seeds, Rooms A/B/C) ===")
    room_benchmarks = {}
    room_best_anchors: Dict[str, dict] = {}
    room_objects: Dict[str, tuple] = {}

    for preset_id in ["room_a", "room_b", "room_c"]:
        room = Room(preset_id)
        obstacles = get_room_obstacles(room)
        raw_grid = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.45)
        train_targets = np.array([p for p in raw_grid if not any(o.contains_point(p, 0.12) for o in obstacles)])
        val_targets = sample_obstacle_free_targets(room, obstacles, n_targets=60, seed=2026)

        opt = AnchorOptimizer(room, n_anchors=n_anchors)
        gdop_fn = lambda x: opt.evaluate_gdop_objective(x, train_targets)
        cof_fn = lambda x: opt.evaluate_cof_gdop_objective(
            x, train_targets, obstacles=obstacles,
            lambda_vdop=0.65, lambda_p95=0.25, lambda_nlos=4.0, lambda_mount=0.50,
        )

        ceil_anc = AnchorPlacementGenerator.generate(room, "deliberate_coplanar", n_anchors=n_anchors, seed=42)
        corner_anc = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=n_anchors, seed=42)
        ceil_eval = evaluate_nlos_layout(room, ceil_anc, val_targets, obstacles, noise_sigma=noise_sigma_base, seed=777)
        corner_eval = evaluate_nlos_layout(room, corner_anc, val_targets, obstacles, noise_sigma=noise_sigma_base, seed=777)

        keys = ["de_gdop", "pso_gdop", "depso_gdop", "de_cof", "pso_cof", "depso_cof"]
        algos = {k: [] for k in keys}
        conv_curves = {k: [] for k in keys}
        best_anc = {}
        best_obj = {k: float("inf") for k in keys}

        for s in seeds:
            runs = [
                ("de_gdop",    *opt.optimize_de_cost(gdop_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
                ("pso_gdop",   *opt.optimize_particle_swarm_cost(gdop_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
                ("depso_gdop", *opt.optimize_hybrid_depso(training_targets=train_targets, cost_fn=gdop_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
                ("de_cof",     *opt.optimize_de_cost(cof_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
                ("pso_cof",    *opt.optimize_particle_swarm_cost(cof_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
                ("depso_cof",  *opt.optimize_hybrid_depso(training_targets=train_targets, obstacles=obstacles, cost_fn=cof_fn, pop_size=pop_size, max_iter=max_iter, seed=s)),
            ]
            for k, anc, f_val, meta in runs:
                ev = evaluate_nlos_layout(room, anc, val_targets, obstacles, noise_sigma=noise_sigma_base, seed=777)
                algos[k].append((f_val, meta["function_evaluations"], ev))
                conv_curves[k].append(meta["convergence_history"])
                if f_val < best_obj[k]:
                    best_obj[k] = f_val
                    best_anc[k] = anc

        err_avg = {k: np.mean([x[2]["_err_3d"] for x in algos[k]], axis=0) for k in keys}
        err_avg["coplanar_ceiling"] = ceil_eval["_err_3d"]
        err_avg["corner_staggered"] = corner_eval["_err_3d"]

        room_benchmarks[preset_id] = {
            "room_name": room.name,
            "dimensions": [room.length, room.width, round(room.height, 4)],
            "obstacles": [o.to_dict() for o in obstacles],
            "coplanar_ceiling": summarize_eval(ceil_eval),
            "corner_staggered": summarize_eval(corner_eval),
            **{k: summarize_runs(algos[k]) for k in keys},
            "convergence_mean": {
                k: [round(float(v), 4) for v in np.mean(conv_curves[k], axis=0)]
                for k in keys
            },
            "wilcoxon_tests": {
                # Optimizer effect on SAME objective (COF-GDOP)
                "depso_cof_vs_de_cof":     paired_wilcoxon(err_avg["de_cof"], err_avg["depso_cof"]),
                "depso_cof_vs_pso_cof":    paired_wilcoxon(err_avg["pso_cof"], err_avg["depso_cof"]),
                "de_cof_vs_pso_cof":       paired_wilcoxon(err_avg["pso_cof"], err_avg["de_cof"]),
                # Objective effect on SAME optimizer
                "de_cof_vs_de_gdop":       paired_wilcoxon(err_avg["de_gdop"], err_avg["de_cof"]),
                "pso_cof_vs_pso_gdop":     paired_wilcoxon(err_avg["pso_gdop"], err_avg["pso_cof"]),
                "depso_cof_vs_depso_gdop": paired_wilcoxon(err_avg["depso_gdop"], err_avg["depso_cof"]),
                # Optimizer effect on GDOP-only
                "depso_gdop_vs_de_gdop":   paired_wilcoxon(err_avg["de_gdop"], err_avg["depso_gdop"]),
                "depso_gdop_vs_pso_gdop":  paired_wilcoxon(err_avg["pso_gdop"], err_avg["depso_gdop"]),
                # Baselines
                "depso_cof_vs_corner":     paired_wilcoxon(err_avg["corner_staggered"], err_avg["depso_cof"]),
                "depso_cof_vs_coplanar":   paired_wilcoxon(err_avg["coplanar_ceiling"], err_avg["depso_cof"]),
                "de_cof_vs_corner":        paired_wilcoxon(err_avg["corner_staggered"], err_avg["de_cof"]),
                "de_cof_vs_coplanar":      paired_wilcoxon(err_avg["coplanar_ceiling"], err_avg["de_cof"]),
            },
            "best_anchors": {k: [[round(float(v), 3) for v in a] for a in best_anc[k]] for k in ["de_cof", "pso_cof", "depso_cof"]},
            "corner_anchors": [[round(float(v), 3) for v in a] for a in corner_anc],
            "ceil_anchors": [[round(float(v), 3) for v in a] for a in ceil_anc],
        }
        room_best_anchors[preset_id] = {
            "coplanar_ceiling": ceil_anc,
            "corner_staggered": corner_anc,
            "de_cof": best_anc["de_cof"],
            "pso_cof": best_anc["pso_cof"],
            "depso_cof": best_anc["depso_cof"],
        }
        room_objects[preset_id] = (room, obstacles, val_targets)

        rb = room_benchmarks[preset_id]
        print(
            f"  [{preset_id}] Ceil={rb['coplanar_ceiling']['rmse_3d']:.3f} | Corner={rb['corner_staggered']['rmse_3d']:.3f} | "
            f"DE-GDOP={rb['de_gdop']['rmse_3d_mean']:.3f} | PSO-GDOP={rb['pso_gdop']['rmse_3d_mean']:.3f} | A-DEPSO-GDOP={rb['depso_gdop']['rmse_3d_mean']:.3f} | "
            f"DE-COF={rb['de_cof']['rmse_3d_mean']:.3f} (obj {rb['de_cof']['obj_mean']:.3f}) | "
            f"PSO-COF={rb['pso_cof']['rmse_3d_mean']:.3f} (obj {rb['pso_cof']['obj_mean']:.3f}) | "
            f"A-DEPSO-COF={rb['depso_cof']['rmse_3d_mean']:.3f} (obj {rb['depso_cof']['obj_mean']:.3f}) | "
            f"p(ADEPSO-COF vs DE-COF)={rb['wilcoxon_tests']['depso_cof_vs_de_cof']['wilcoxon_p']:.4f}"
        )

    print("\n=== [2/4] Noise-Regime Crossover Sweep (sigma = 0.05, 0.10, 0.15, 0.19 m) ===")
    sigmas = [0.05, 0.10, 0.15, 0.19]
    noise_crossover = {}
    for preset_id in ["room_a", "room_b", "room_c"]:
        room, obstacles, val_targets = room_objects[preset_id]
        anc_map = room_best_anchors[preset_id]
        noise_crossover[preset_id] = []
        for sig in sigmas:
            row = {"sigma_m": sig}
            for lbl in ["coplanar_ceiling", "corner_staggered", "de_cof", "depso_cof"]:
                ev = evaluate_nlos_layout(room, anc_map[lbl], val_targets, obstacles, noise_sigma=sig, seed=777)
                row[lbl] = {
                    "rmse_3d": round(ev["rmse_3d"], 4),
                    "rmse_xy": round(ev["rmse_xy"], 4),
                    "rmse_z": round(ev["rmse_z"], 4),
                    "p95_3d": round(ev["p95_3d"], 4),
                    "mean_vdop": round(ev["mean_vdop"], 2),
                }
            noise_crossover[preset_id].append(row)
            print(
                f"  [{preset_id}] sigma={sig:.2f}m: Ceil={row['coplanar_ceiling']['rmse_3d']:.3f} (Z={row['coplanar_ceiling']['rmse_z']:.3f}) | "
                f"Corner={row['corner_staggered']['rmse_3d']:.3f} | "
                f"DE-COF={row['de_cof']['rmse_3d']:.3f} | A-DEPSO-COF={row['depso_cof']['rmse_3d']:.3f} (Z={row['depso_cof']['rmse_z']:.3f})"
            )

    print("\n=== [3/4] Vertical Stagger Sweep at sigma = 0.05 m AND sigma = 0.15 m ===")
    room_a = Room("room_a")
    est_a = Multilateration3DEstimator(room_a)
    val_open = room_a.sample_uniform_targets(n_samples=60, seed=555)
    z_top = room_a.height - 0.15
    staggers = [0.0, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.24]
    stagger_sweep = {}
    for sig in [0.05, 0.15]:
        rows = []
        for dz in staggers:
            z_low = max(0.20, z_top - dz)
            anc = np.array([
                [0.3, 0.3, z_low], [9.7, 0.3, z_top], [0.3, 9.7, z_top], [9.7, 9.7, z_low],
                [0.3, 0.3, z_top], [9.7, 0.3, z_low], [0.3, 9.7, z_low], [9.7, 9.7, z_top],
            ], dtype=np.float64)
            rng = np.random.default_rng(101)
            e3, exy, ez, gdops, vdops = [], [], [], [], []
            for t in val_open:
                d_true = np.linalg.norm(anc - t, axis=1)
                d_meas = np.maximum(0.01, d_true + rng.normal(0.0, sig, size=len(anc)))
                r = est_a.estimate(anc, d_meas, true_pos=t, enforce_bounds=True)
                e3.append(r.error_3d); exy.append(r.error_horizontal); ez.append(r.error_vertical)
                gdops.append(min(r.gdop, 100.0) if np.isfinite(r.gdop) else 100.0)
                vdops.append(min(r.vdop, 100.0) if np.isfinite(r.vdop) else 100.0)
            rows.append({
                "delta_z_m": round(float(dz), 2),
                "z_low_m": round(float(z_low), 2),
                "z_high_m": round(float(z_top), 2),
                "rmse_3d_m": round(float(np.sqrt(np.mean(np.square(e3)))), 4),
                "rmse_xy_m": round(float(np.sqrt(np.mean(np.square(exy)))), 4),
                "rmse_z_m": round(float(np.sqrt(np.mean(np.square(ez)))), 4),
                "mean_gdop": round(float(np.mean(gdops)), 3),
                "mean_vdop": round(float(np.mean(vdops)), 3),
            })
        stagger_sweep[f"sigma_{sig:.2f}"] = rows
        print(f"  sigma={sig:.2f}m: dz=0.00 Z={rows[0]['rmse_z_m']:.3f} VDOP={rows[0]['mean_vdop']:.2f} | dz=0.25 Z={rows[1]['rmse_z_m']:.3f} | dz=1.00 Z={rows[4]['rmse_z_m']:.3f} | dz=2.24 Z={rows[-1]['rmse_z_m']:.3f} VDOP={rows[-1]['mean_vdop']:.2f}")

    print("\n=== [4/4] Leak-Free Stage-2 Physics-Guided Corrector (NO n_NLOS!) — Rooms A, B, C + Cross-Room ===")
    corrector_rooms = {}
    cached_tr_te = {}

    for preset_id in ["room_a", "room_b", "room_c"]:
        room, obstacles, _ = room_objects[preset_id]
        tr_pts = sample_obstacle_free_targets(room, obstacles, n_targets=300, seed=3001)
        te_pts = sample_obstacle_free_targets(room, obstacles, n_targets=120, seed=3002)
        corrector_rooms[preset_id] = {}
        cached_tr_te[preset_id] = {}

        for lbl in ["coplanar_ceiling", "corner_staggered", "de_cof", "depso_cof"]:
            anc = room_best_anchors[preset_id][lbl]
            ev_tr = evaluate_nlos_layout(room, anc, tr_pts, obstacles, noise_sigma=0.05, seed=4001)
            ev_te = evaluate_nlos_layout(room, anc, te_pts, obstacles, noise_sigma=0.05, seed=4002)

            # STRICTLY NO n_NLOS passed — 15 runtime Stage-1 features ONLY!
            X_tr = extract_physics_features(
                ev_tr["_est_pos"], ev_tr["_dists"], ev_tr["_resids"],
                ev_tr["_gdop"], ev_tr["_hdop"], ev_tr["_vdop"],
                nlos_count=None,
            )
            X_te = extract_physics_features(
                ev_te["_est_pos"], ev_te["_dists"], ev_te["_resids"],
                ev_te["_gdop"], ev_te["_hdop"], ev_te["_vdop"],
                nlos_count=None,
            )
            err_tr = ev_tr["_est_pos"] - tr_pts
            corr = PhysicsGuidedResidualCorrector(n_centers=45, gamma=0.06, ridge_alpha=2.0, seed=42)
            corr.fit(X_tr, err_tr)
            bounds = ((0.0, room.length), (0.0, room.width), (0.0, room.height))
            p_corr = corr.correct(ev_te["_est_pos"], X_te, bounds=bounds, correct_z_only=False)
            evec = p_corr - te_pts
            e3_c = np.linalg.norm(evec, axis=1)
            exy_c = np.linalg.norm(evec[:, :2], axis=1)
            ez_c = np.abs(evec[:, 2])

            s1_rmse = ev_te["rmse_3d"]
            s2_rmse = float(np.sqrt(np.mean(e3_c ** 2)))
            rmse_pct = ((s2_rmse - s1_rmse) / s1_rmse) * 100.0
            corrector_rooms[preset_id][lbl] = {
                "n_features": int(X_tr.shape[1]),
                "stage1_rmse_3d": round(s1_rmse, 4),
                "stage2_rmse_3d": round(s2_rmse, 4),
                "rmse_3d_pct_change": round(rmse_pct, 2),
                "stage1_rmse_xy": round(ev_te["rmse_xy"], 4),
                "stage2_rmse_xy": round(float(np.sqrt(np.mean(exy_c ** 2))), 4),
                "stage1_rmse_z": round(ev_te["rmse_z"], 4),
                "stage2_rmse_z": round(float(np.sqrt(np.mean(ez_c ** 2))), 4),
                "wilcoxon_3d": paired_wilcoxon(ev_te["_err_3d"], e3_c),
                "wilcoxon_z": paired_wilcoxon(ev_te["_err_z"], ez_c),
            }
            cached_tr_te[preset_id][lbl] = (X_tr, err_tr, X_te, ev_te["_est_pos"], te_pts, ev_te["_err_3d"], ev_te["_err_z"], bounds)
            cr = corrector_rooms[preset_id][lbl]
            print(f"  [{preset_id}] {lbl:16s}: 3D {cr['stage1_rmse_3d']:.4f} -> {cr['stage2_rmse_3d']:.4f} ({cr['rmse_3d_pct_change']:+.1f}% RMSE, p={cr['wilcoxon_3d']['wilcoxon_p']:.5f}) | Z {cr['stage1_rmse_z']:.4f} -> {cr['stage2_rmse_z']:.4f}")

    # Cross-room generalization: Train on Rooms B+C -> Test on completely unseen Room A (normalized coordinates!)
    cross_room = {}
    for lbl in ["coplanar_ceiling", "corner_staggered", "depso_cof"]:
        # Normalize x,y,z by room span? Test raw features first (honest real transfer without room-map cheating!)
        Xb, eb = cached_tr_te["room_b"][lbl][0], cached_tr_te["room_b"][lbl][1]
        Xc, ec = cached_tr_te["room_c"][lbl][0], cached_tr_te["room_c"][lbl][1]
        X_te_a, est_a_te, tp_a, e3_s1_a, ez_s1_a, bnd_a = cached_tr_te["room_a"][lbl][2:]

        # Exclude absolute (x, y) coords -> position-invariant physics features only (z, DOP, dist stats, residuals)!
        inv_cols = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
        X_tr_bc = np.vstack([Xb[:, inv_cols], Xc[:, inv_cols]])
        e_tr_bc = np.vstack([eb, ec])
        corr_x = PhysicsGuidedResidualCorrector(n_centers=45, gamma=0.06, ridge_alpha=5.0, seed=42)
        corr_x.fit(X_tr_bc, e_tr_bc)
        p_corr_z = corr_x.correct(est_a_te, X_te_a[:, inv_cols], bounds=bnd_a, correct_z_only=True)
        evec_z = p_corr_z - tp_a
        e3_cz = np.linalg.norm(evec_z, axis=1)
        ez_cz = np.abs(evec_z[:, 2])
        s1_3d = float(np.sqrt(np.mean(e3_s1_a ** 2)))
        s2_3d = float(np.sqrt(np.mean(e3_cz ** 2)))
        s1_z = float(np.sqrt(np.mean(ez_s1_a ** 2)))
        s2_z = float(np.sqrt(np.mean(ez_cz ** 2)))
        cross_room[lbl] = {
            "train_rooms": "Rooms B + C (600 pts, 13 invariant features, Z-only)",
            "test_room": "Unseen Room A (120 pts)",
            "stage1_rmse_3d": round(s1_3d, 4),
            "stage2_rmse_3d": round(s2_3d, 4),
            "rmse_3d_pct_change": round(((s2_3d - s1_3d) / s1_3d) * 100.0, 2),
            "stage1_rmse_z": round(s1_z, 4),
            "stage2_rmse_z": round(s2_z, 4),
            "rmse_z_pct_change": round(((s2_z - s1_z) / s1_z) * 100.0, 2),
            "wilcoxon_3d": paired_wilcoxon(e3_s1_a, e3_cz),
            "wilcoxon_z": paired_wilcoxon(ez_s1_a, ez_cz),
        }
        cx = cross_room[lbl]
        print(f"  [CROSS B+C -> A] {lbl:16s}: 3D {cx['stage1_rmse_3d']:.4f} -> {cx['stage2_rmse_3d']:.4f} ({cx['rmse_3d_pct_change']:+.1f}%, p={cx['wilcoxon_3d']['wilcoxon_p']:.5f}) | Z {cx['stage1_rmse_z']:.4f} -> {cx['stage2_rmse_z']:.4f}")

    out = {
        "metadata": {
            "n_seeds": len(seeds),
            "seeds": seeds,
            "pop_size": pop_size,
            "max_iter": max_iter,
            "nfe_per_run": pop_size * (max_iter + 1),
            "n_anchors": n_anchors,
            "base_noise_sigma_m": noise_sigma_base,
            "stage2_features": "15 runtime Stage-1 features (NO ground-truth n_NLOS)",
            "runtime_seconds": round(time.time() - t0, 2),
        },
        "public_validation": public_validation,
        "room_benchmarks_2x3": room_benchmarks,
        "noise_crossover": noise_crossover,
        "vertical_stagger_sweep": stagger_sweep,
        "corrector_leak_free": corrector_rooms,
        "corrector_cross_room_BC_to_A": cross_room,
    }
    out_path = REPO_ROOT / "data" / "revised_experiments.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nDONE in {out['metadata']['runtime_seconds']}s -> Saved {out_path}")


if __name__ == "__main__":
    main()
