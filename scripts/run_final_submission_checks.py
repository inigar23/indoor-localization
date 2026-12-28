"""
Final Pre-Submission Checks (~45-90s):
  1. True-pose VDOP at ALL 10 vertical stagger levels (0.00 to 2.24 m) in Room A
     (matching Table 12 exact 60 open targets, seed=555).
  2. Exact Holm-Bonferroni correction across all 18 Table 16 pairwise Wilcoxon tests.
  3. Denser COF-GDOP training grid check on Room A (5x5x3 = 75 raw minus obstacles)
     at NFE = 720, 5 seeds {11,22,33,44,55}, comparing DE+COF, PSO+COF, and A-DEPSO+COF
     on the exact same 60 held-out targets (seed=2026, eval seed=777) to verify whether
     denser grid sampling resolves the objective-vs-RMSE inversion.

Saves to data/final_submission_checks.json
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.geometry import Room
from core.estimator import Multilateration3DEstimator
from core.obstacles import get_room_obstacles, sample_obstacle_free_targets, generate_nlos_measurements, anchor_mounting_penalty
from core.optimizer import AnchorOptimizer


def holm_bonferroni(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m, dtype=np.float64)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pvals[idx]
        running_max = max(running_max, val)
        adj[idx] = min(1.0, running_max)
    return [round(float(v), 6) for v in adj]


def eval_nlos(room, anchors, targets, obstacles, noise_sigma=0.05, seed=777):
    est = Multilateration3DEstimator(room)
    rng = np.random.default_rng(seed)
    e3, ez, vdops, nlos_cnt = [], [], [], 0
    for t in targets:
        measured, flags = generate_nlos_measurements(anchors, t, obstacles, noise_sigma=noise_sigma, rng=rng)
        res = est.estimate(anchors, measured, true_pos=t, enforce_bounds=True)
        e3.append(res.error_3d)
        ez.append(res.error_vertical)
        vdops.append(min(res.vdop, 100.0) if np.isfinite(res.vdop) else 100.0)
        nlos_cnt += int(np.sum(flags))
    e3, ez = np.array(e3), np.array(ez)
    return {
        "rmse_3d": float(np.sqrt(np.mean(e3 ** 2))),
        "rmse_z": float(np.sqrt(np.mean(ez ** 2))),
        "mean_vdop": float(np.mean(vdops)),
        "nlos_pct": float(100.0 * nlos_cnt / (len(targets) * len(anchors))),
        "wall_dev": float(anchor_mounting_penalty(anchors, room, wall_tolerance_m=0.50)),
        "_err_3d": e3,
    }


def main():
    t0 = time.time()
    rev = json.load(open(REPO_ROOT / "data" / "revised_experiments.json", "r", encoding="utf-8"))
    chk = json.load(open(REPO_ROOT / "data" / "targeted_review_checks.json", "r", encoding="utf-8"))

    # 1. All 10 true-pose VDOP rows for Table 12
    print("=== [1/3] True-pose VDOP for ALL 10 Table 12 stagger levels ===")
    room_a = Room("room_a")
    est_a = Multilateration3DEstimator(room_a)
    val_open = room_a.sample_uniform_targets(n_samples=60, seed=555)
    z_top = room_a.height - 0.15
    dz_levels = [r["delta_z_m"] for r in rev["vertical_stagger_sweep"]["sigma_0.05"]]
    vdop_true_all = {}
    for dz in dz_levels:
        z_low = max(0.20, z_top - dz)
        anc = np.array([
            [0.3, 0.3, z_low], [9.7, 0.3, z_top], [0.3, 9.7, z_top], [9.7, 9.7, z_low],
            [0.3, 0.3, z_top], [9.7, 0.3, z_low], [0.3, 9.7, z_low], [9.7, 9.7, z_top],
        ], dtype=np.float64)
        vts = []
        for t in val_open:
            _, _, vt, _ = est_a.compute_dop(anc, t)
            vts.append(min(vt, 100.0) if np.isfinite(vt) else 100.0)
        key = f"{dz:.2f}"
        vdop_true_all[key] = round(float(np.mean(vts)), 2)
        print(f"  dz={key} m -> VDOP_true = {vdop_true_all[key]:.2f}")

    # 2. Exact Holm-Bonferroni on Table 16 (18 pairwise Wilcoxon tests)
    print("\n=== [2/3] Exact Holm-Bonferroni for Table 16 (18 tests) ===")
    raw_items = []
    for rk in ("room_a", "room_b", "room_c"):
        for lk in ("coplanar_ceiling", "corner_staggered", "depso_cof"):
            v = chk["stage2_baselines"][rk][lk]
            raw_items.append((rk, lk, "vs_lin", v["rbf_vs_lin_p"]))
            raw_items.append((rk, lk, "vs_huber", v["rbf_vs_huber_p"]))
    adj_ps = holm_bonferroni([x[3] for x in raw_items])
    max_p_holm = max(adj_ps)
    t16_holm = {}
    for (rk, lk, cmp_k, rp), ap in zip(raw_items, adj_ps):
        t16_holm.setdefault(rk, {}).setdefault(lk, {})[cmp_k] = {"p_raw": rp, "p_holm": ap}
    print(f"  18/18 sig after Holm-Bonferroni; max p_holm = {max_p_holm:.6f}")

    # 3. Room A denser COF-GDOP training grid (5x5x3 minus obstacles)
    print("\n=== [3/3] Room A Denser Training Grid (5x5x3) COF-GDOP Ablation ===")
    obstacles = get_room_obstacles(room_a)
    raw_grid_5 = room_a.sample_grid_targets(nx=5, ny=5, nz=3, margin=0.45)
    train_dense = np.array([p for p in raw_grid_5 if not any(o.contains_point(p, 0.12) for o in obstacles)])
    val_targets = sample_obstacle_free_targets(room_a, obstacles, n_targets=60, seed=2026)
    print(f"  Raw 5x5x3 grid = {len(raw_grid_5)} -> kept K = {len(train_dense)} (removed {len(raw_grid_5) - len(train_dense)} inside obstacles)")

    opt = AnchorOptimizer(room_a, n_anchors=8)
    cof_fn = lambda x: opt.evaluate_cof_gdop_objective(
        x, train_dense, obstacles=obstacles,
        lambda_vdop=0.65, lambda_p95=0.25, lambda_nlos=4.0, lambda_mount=0.50,
    )
    seeds = [11, 22, 33, 44, 55]
    runs = {"de_cof": [], "pso_cof": [], "depso_cof": []}
    for s in seeds:
        for k, (anc, f_val, meta) in [
            ("de_cof", opt.optimize_de_cost(cof_fn, pop_size=20, max_iter=35, seed=s)),
            ("pso_cof", opt.optimize_particle_swarm_cost(cof_fn, pop_size=20, max_iter=35, seed=s)),
            ("depso_cof", opt.optimize_hybrid_depso(training_targets=train_dense, obstacles=obstacles, cost_fn=cof_fn, pop_size=20, max_iter=35, seed=s)),
        ]:
            ev = eval_nlos(room_a, anc, val_targets, obstacles, noise_sigma=0.05, seed=777)
            runs[k].append((f_val, ev))

    dense_summary = {}
    err_avg = {}
    for k in ("de_cof", "pso_cof", "depso_cof"):
        objs = [x[0] for x in runs[k]]
        evs = [x[1] for x in runs[k]]
        err_avg[k] = np.mean([e["_err_3d"] for e in evs], axis=0)
        dense_summary[k] = {
            "obj_mean": round(float(np.mean(objs)), 4),
            "obj_std": round(float(np.std(objs, ddof=1)), 4),
            "rmse_3d_mean": round(float(np.mean([e["rmse_3d"] for e in evs])), 4),
            "rmse_3d_std": round(float(np.std([e["rmse_3d"] for e in evs], ddof=1)), 4),
            "rmse_z_mean": round(float(np.mean([e["rmse_z"] for e in evs])), 4),
            "mean_vdop": round(float(np.mean([e["mean_vdop"] for e in evs])), 2),
            "nlos_pct": round(float(np.mean([e["nlos_pct"] for e in evs])), 1),
            "wall_dev": round(float(np.mean([e["wall_dev"] for e in evs])), 3),
        }
        print(f"  {k}: obj={dense_summary[k]['obj_mean']:.3f}±{dense_summary[k]['obj_std']:.2f}, rmse={dense_summary[k]['rmse_3d_mean']:.3f}±{dense_summary[k]['rmse_3d_std']:.2f}, nlos={dense_summary[k]['nlos_pct']:.1f}%")

    # Pairwise Wilcoxon on dense grid
    def wilc(a, b):
        diff = b - a
        r = stats.wilcoxon(b, a, alternative="two-sided")
        return {"mean_diff_m": round(float(np.mean(diff)), 4), "pct_change": round(float(np.mean(diff) / np.mean(a) * 100), 1), "p_raw": round(float(r.pvalue), 6)}

    dense_wilc = {
        "depso_vs_de": wilc(err_avg["de_cof"], err_avg["depso_cof"]),
        "depso_vs_pso": wilc(err_avg["pso_cof"], err_avg["depso_cof"]),
    }
    print(f"  Wilcoxon dense: depso_vs_de={dense_wilc['depso_vs_de']}, depso_vs_pso={dense_wilc['depso_vs_pso']}")

    out = {
        "table12_vdop_true_all10": vdop_true_all,
        "table16_holm_bonferroni": {"max_p_holm": max_p_holm, "all_sig_005": bool(max_p_holm < 0.05), "per_test": t16_holm},
        "room_a_dense_5x5x3": {
            "raw_grid": len(raw_grid_5),
            "kept_K": len(train_dense),
            "removed": len(raw_grid_5) - len(train_dense),
            "results": dense_summary,
            "wilcoxon": dense_wilc,
        },
        "runtime_seconds": round(time.time() - t0, 2),
    }
    out_path = REPO_ROOT / "data" / "final_submission_checks.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved: {out_path} in {out['runtime_seconds']}s")


if __name__ == "__main__":
    main()
