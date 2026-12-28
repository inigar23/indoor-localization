"""
Targeted Reviewer-Response Experiments & Diagnostics (fast, ~45-70s):
  1. Holm-Bonferroni step-down correction across all 21 Table 10 pairwise Wilcoxon tests.
  2. Exact training-grid size K per room (nx=3, ny=3, nz=3 minus obstacle points).
  3. Common Random Numbers (CRN) noise-regime sweep (sigma = 0.05, 0.10, 0.15, 0.19 m)
     + diagnostic of why DE+COF in Room C improved with larger sigma (check local-min/bias cancellation).
  4. Vertical stagger dz = 0.00 vs 0.25 m diagnostic (true-pose VDOP vs estimated-pose VDOP,
     ceiling-bound clipping rate, and LLS initialization flip rate).
  5. Stage-2 Zero-Hardware Baselines across Rooms A, B, and C (leak-free 15 runtime features):
       - Unweighted TRF NLLS (Stage 1)
       - Robust Huber-Loss TRF NLLS (scipy loss='huber', zero training data!)
       - Linear Ridge (no RBF kernel)
       - RBF-Ridge (proposed Stage 2)
     Plus median vs mean outlier check for B+C -> A Corner (p = 0.691 vs -29.6% RMSE).
  6. Higher-budget NFE = 2,000 check (pop_size=20, max_iter=99, 3 seeds) on Room A
     comparing DE+COF, PSO+COF, and A-DEPSO+COF to test whether NFE=720 caused budget artifacts.

Saves to data/targeted_review_checks.json
"""

import json
import sys
import time
from pathlib import Path
import numpy as np
from scipy import stats
from scipy.optimize import least_squares

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from core.geometry import Room
from core.estimator import Multilateration3DEstimator
from core.obstacles import get_room_obstacles, sample_obstacle_free_targets, generate_nlos_measurements, compute_nlos_matrix
from core.optimizer import AnchorOptimizer
from core.corrector import extract_physics_features, PhysicsGuidedResidualCorrector


def holm_bonferroni(pvals: list) -> list:
    """Returns Holm-Bonferroni adjusted p-values preserving original order."""
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m, dtype=np.float64)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pvals[idx]
        running_max = max(running_max, val)
        adj[idx] = min(1.0, running_max)
    return [round(float(v), 6) for v in adj]


def estimate_huber(est: Multilateration3DEstimator, anchors: np.ndarray, dists: np.ndarray, f_scale: float = 0.10):
    room = est.room
    p0 = np.clip(est.linear_initial_estimate(anchors, dists), [0.0, 0.0, 0.0], [room.length, room.width, room.height])
    res = least_squares(
        lambda p: np.linalg.norm(p - anchors, axis=1) - dists,
        p0,
        bounds=([0.0, 0.0, 0.0], [room.length, room.width, room.height]),
        method="trf",
        loss="huber",
        f_scale=f_scale,
        ftol=1e-7, xtol=1e-7, gtol=1e-7, max_nfev=300,
    )
    return res.x


def eval_crn(room, anchors, targets, obstacles, Z_noise, sigma):
    est = Multilateration3DEstimator(room)
    is_nlos, bias_mat, extra_sig_mat = compute_nlos_matrix(anchors, targets, obstacles)
    e3, ez = [], []
    n_clip = 0
    for i, t in enumerate(targets):
        d_true = np.linalg.norm(anchors - t, axis=1)
        tot_sig = np.sqrt(sigma ** 2 + extra_sig_mat[i] ** 2)
        d_meas = np.maximum(0.01, d_true + bias_mat[i] + tot_sig * Z_noise[i])
        r = est.estimate(anchors, d_meas, true_pos=t, enforce_bounds=True)
        e3.append(r.error_3d); ez.append(r.error_vertical)
        if r.estimated_pos[2] >= room.height - 1e-3 or r.estimated_pos[2] <= 1e-3:
            n_clip += 1
    return {
        "rmse_3d": round(float(np.sqrt(np.mean(np.square(e3)))), 4),
        "rmse_z": round(float(np.sqrt(np.mean(np.square(ez)))), 4),
        "bound_clipped_pct": round(100.0 * n_clip / len(targets), 1),
    }


def main():
    t0 = time.time()
    rev = json.load(open(REPO_ROOT / "data" / "revised_experiments.json", "r", encoding="utf-8"))

    # 1. Holm-Bonferroni on all 21 Table 10 p-values
    print("=== [1/6] Holm-Bonferroni Correction (21 Table 10 tests) ===")
    test_keys = [
        "depso_cof_vs_de_cof", "depso_cof_vs_pso_cof", "de_cof_vs_de_gdop",
        "pso_cof_vs_pso_gdop", "depso_cof_vs_depso_gdop",
        "depso_cof_vs_corner", "depso_cof_vs_coplanar",
    ]
    raw_items = []
    for rk in ("room_a", "room_b", "room_c"):
        for tk in test_keys:
            raw_items.append((rk, tk, rev["room_benchmarks_2x3"][rk]["wilcoxon_tests"][tk]["wilcoxon_p"]))
    adj_ps = holm_bonferroni([x[2] for x in raw_items])
    holm_map = {}
    for (rk, tk, rp), ap in zip(raw_items, adj_ps):
        holm_map.setdefault(rk, {})[tk] = {"p_raw": rp, "p_holm": ap, "sig_holm_005": bool(ap < 0.05)}
        if rk == "room_b" and tk == "depso_cof_vs_de_cof" or (rp < 0.05) != (ap < 0.05):
            print(f"  CHANGED/CHECK: {rk} {tk}: p_raw={rp:.5f} -> p_holm={ap:.5f} (sig={ap < 0.05})")
    print(f"  Total raw sig={sum(x[2] < 0.05 for x in raw_items)}/21, Holm sig={sum(a < 0.05 for a in adj_ps)}/21")

    # 2. Exact training grid size K per room
    print("\n=== [2/6] Exact Training Grid Size K ===")
    k_counts = {}
    for rk in ("room_a", "room_b", "room_c"):
        room = Room(rk)
        obs = get_room_obstacles(room)
        raw_grid = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.45)
        kept = [p for p in raw_grid if not any(o.contains_point(p, 0.12) for o in obs)]
        k_counts[rk] = {"raw_grid": len(raw_grid), "kept_K": len(kept), "removed": len(raw_grid) - len(kept)}
        print(f"  {rk}: raw={len(raw_grid)} -> K={len(kept)} (removed {len(raw_grid)-len(kept)} inside obstacles)")

    # 3. CRN Noise Sweep (fixed Z ~ N(0,1))
    print("\n=== [3/6] Common Random Numbers (CRN) Noise Sweep ===")
    crn_results = {}
    for rk in ("room_a", "room_b", "room_c"):
        room = Room(rk)
        obs = get_room_obstacles(room)
        val_t = sample_obstacle_free_targets(room, obs, n_targets=60, seed=2026)
        Z = np.random.default_rng(777).normal(0.0, 1.0, size=(len(val_t), 8))
        crn_results[rk] = []
        rb = rev["room_benchmarks_2x3"][rk]
        ancs = {
            "coplanar_ceiling": np.array(rb["ceil_anchors"]),
            "corner_staggered": np.array(rb["corner_anchors"]),
            "de_cof": np.array(rb["best_anchors"]["de_cof"]),
            "depso_cof": np.array(rb["best_anchors"]["depso_cof"]),
        }
        for sig in [0.05, 0.10, 0.15, 0.19]:
            row = {"sigma_m": sig}
            for k, a in ancs.items():
                row[k] = eval_crn(room, a, val_t, obs, Z, sig)
            crn_results[rk].append(row)
        print(f"  {rk} DE-COF CRN: {[r['de_cof']['rmse_3d'] for r in crn_results[rk]]} | clipped%: {[r['de_cof']['bound_clipped_pct'] for r in crn_results[rk]]}")
        print(f"  {rk} A-DEPSO CRN: {[r['depso_cof']['rmse_3d'] for r in crn_results[rk]]} | Ceil CRN: {[r['coplanar_ceiling']['rmse_3d'] for r in crn_results[rk]]}")

    # 4. Vertical stagger dz = 0.00 vs 0.25 vs 1.00 vs 2.24 diagnostic
    print("\n=== [4/6] Vertical Stagger dz = 0.00 vs 0.25 Diagnostic ===")
    room_a = Room("room_a")
    est_a = Multilateration3DEstimator(room_a)
    val_open = room_a.sample_uniform_targets(n_samples=60, seed=555)
    z_top = room_a.height - 0.15
    stagger_diag = {}
    for sig in [0.05, 0.15]:
        stagger_diag[f"sigma_{sig:.2f}"] = []
        for dz in [0.0, 0.25, 0.50, 1.00, 2.24]:
            z_low = max(0.20, z_top - dz)
            anc = np.array([
                [0.3, 0.3, z_low], [9.7, 0.3, z_top], [0.3, 9.7, z_top], [9.7, 9.7, z_low],
                [0.3, 0.3, z_top], [9.7, 0.3, z_low], [0.3, 9.7, z_low], [9.7, 9.7, z_top],
            ], dtype=np.float64)
            rng = np.random.default_rng(101)
            vd_true, vd_est, ez_list = [], [], []
            n_ceil_clip, n_floor_clip, n_lls_flip = 0, 0, 0
            for t in val_open:
                _, _, vt, _ = est_a.compute_dop(anc, t)
                vd_true.append(min(vt, 100.0) if np.isfinite(vt) else 100.0)
                dm = np.maximum(0.01, np.linalg.norm(anc - t, axis=1) + rng.normal(0.0, sig, size=8))
                p0 = est_a.linear_initial_estimate(anc, dm)
                if p0[2] >= room_a.height - 1e-3 or p0[2] <= 1e-3:
                    n_lls_flip += 1
                r = est_a.estimate(anc, dm, true_pos=t, enforce_bounds=True)
                vd_est.append(min(r.vdop, 100.0) if np.isfinite(r.vdop) else 100.0)
                ez_list.append(r.error_vertical)
                if r.estimated_pos[2] >= room_a.height - 1e-3:
                    n_ceil_clip += 1
                if r.estimated_pos[2] <= 1e-3:
                    n_floor_clip += 1
            rec = {
                "dz": dz,
                "vdop_true_pose": round(float(np.mean(vd_true)), 2),
                "vdop_est_pose": round(float(np.mean(vd_est)), 2),
                "rmse_z": round(float(np.sqrt(np.mean(np.square(ez_list)))), 4),
                "ceil_clip_pct": round(100.0 * n_ceil_clip / len(val_open), 1),
                "floor_clip_pct": round(100.0 * n_floor_clip / len(val_open), 1),
                "lls_bound_hit_pct": round(100.0 * n_lls_flip / len(val_open), 1),
            }
            stagger_diag[f"sigma_{sig:.2f}"].append(rec)
            print(f"  sig={sig:.2f} dz={dz:.2f}: VDOP_true={rec['vdop_true_pose']:.2f} VDOP_est={rec['vdop_est_pose']:.2f} Z={rec['rmse_z']:.3f} ceil_clip={rec['ceil_clip_pct']}% floor_clip={rec['floor_clip_pct']}% lls_hit={rec['lls_bound_hit_pct']}%")

    # 5. Stage-2 Zero-Hardware Baselines: Huber NLLS + Linear Ridge (no RBF) vs RBF-Ridge
    print("\n=== [5/6] Stage-2 Baselines (Huber NLS & Linear Ridge vs RBF-Ridge) ===")
    s2_baselines = {}
    for rk in ("room_a", "room_b", "room_c"):
        room = Room(rk)
        obs = get_room_obstacles(room)
        est = Multilateration3DEstimator(room)
        tr_pts = sample_obstacle_free_targets(room, obs, n_targets=300, seed=3001)
        te_pts = sample_obstacle_free_targets(room, obs, n_targets=120, seed=3002)
        rb = rev["room_benchmarks_2x3"][rk]
        s2_baselines[rk] = {}
        for lbl, anc in [
            ("coplanar_ceiling", np.array(rb["ceil_anchors"])),
            ("corner_staggered", np.array(rb["corner_anchors"])),
            ("depso_cof", np.array(rb["best_anchors"]["depso_cof"])),
        ]:
            # Generate exact same tr/te measurements as run_revised_experiments.py
            def gen_set(pts, seed):
                rng = np.random.default_rng(seed)
                ep, dd, rr, gd, hd, vd, e3, hub_e3 = [], [], [], [], [], [], [], []
                for t in pts:
                    m, _ = generate_nlos_measurements(anc, t, obs, noise_sigma=0.05, rng=rng)
                    res = est.estimate(anc, m, true_pos=t, enforce_bounds=True)
                    ep.append(res.estimated_pos); dd.append(m); rr.append(res.residuals)
                    g = min(res.gdop, 100.0) if np.isfinite(res.gdop) else 100.0
                    v = min(res.vdop, 100.0) if np.isfinite(res.vdop) else 100.0
                    gd.append(g); vd.append(v); hd.append(np.sqrt(max(0.0, g**2 - v**2)))
                    e3.append(res.error_3d)
                    ph = estimate_huber(est, anc, m, f_scale=0.10)
                    hub_e3.append(float(np.linalg.norm(ph - t)))
                return np.array(ep), np.array(dd), np.array(rr), np.array(gd), np.array(hd), np.array(vd), np.array(e3), np.array(hub_e3)

            tr_ep, tr_d, tr_r, tr_g, tr_h, tr_v, _, _ = gen_set(tr_pts, 4001)
            te_ep, te_d, te_r, te_g, te_h, te_v, te_e3, te_hub = gen_set(te_pts, 4002)

            X_tr = extract_physics_features(tr_ep, tr_d, tr_r, tr_g, tr_h, tr_v, nlos_count=None)
            X_te = extract_physics_features(te_ep, te_d, te_r, te_g, te_h, te_v, nlos_count=None)
            err_tr = tr_ep - tr_pts
            bnd = ((0.0, room.length), (0.0, room.width), (0.0, room.height))

            # Linear Ridge (no RBF: n_centers = 0 via manual solve)
            mu = np.mean(X_tr, axis=0); sd = np.std(X_tr, axis=0); sd[sd < 1e-8] = 1.0
            Xtr_s = np.clip((X_tr - mu) / sd, -6, 6); Xte_s = np.clip((X_te - mu) / sd, -6, 6)
            Phi_tr = np.hstack([np.ones((len(Xtr_s), 1)), Xtr_s])
            Phi_te = np.hstack([np.ones((len(Xte_s), 1)), Xte_s])
            reg = 2.0 * np.eye(Phi_tr.shape[1]); reg[0, 0] = 0.0
            W_lin = np.linalg.solve(Phi_tr.T @ Phi_tr + reg, Phi_tr.T @ err_tr)
            p_lin = te_ep - Phi_te @ W_lin
            for j, (lo, hi) in enumerate(bnd):
                p_lin[:, j] = np.clip(p_lin[:, j], lo, hi)
            lin_e3 = np.linalg.norm(p_lin - te_pts, axis=1)

            # RBF-Ridge
            corr = PhysicsGuidedResidualCorrector(n_centers=45, gamma=0.06, ridge_alpha=2.0, seed=42)
            corr.fit(X_tr, err_tr)
            p_rbf = corr.correct(te_ep, X_te, bounds=bnd, correct_z_only=False)
            rbf_e3 = np.linalg.norm(p_rbf - te_pts, axis=1)

            s2_baselines[rk][lbl] = {
                "unweighted_nlls_rmse": round(float(np.sqrt(np.mean(te_e3 ** 2))), 4),
                "huber_nlls_rmse": round(float(np.sqrt(np.mean(te_hub ** 2))), 4),
                "linear_ridge_rmse": round(float(np.sqrt(np.mean(lin_e3 ** 2))), 4),
                "rbf_ridge_rmse": round(float(np.sqrt(np.mean(rbf_e3 ** 2))), 4),
                "rbf_vs_lin_p": round(float(stats.wilcoxon(rbf_e3, lin_e3).pvalue), 6),
                "rbf_vs_huber_p": round(float(stats.wilcoxon(rbf_e3, te_hub).pvalue), 6),
            }
            rec = s2_baselines[rk][lbl]
            print(f"  {rk} {lbl:16s}: NLLS={rec['unweighted_nlls_rmse']:.3f} | Huber={rec['huber_nlls_rmse']:.3f} | LinRidge={rec['linear_ridge_rmse']:.3f} | RBF-Ridge={rec['rbf_ridge_rmse']:.3f} (p_vs_lin={rec['rbf_vs_lin_p']:.4f})")

    # Check B+C -> A Corner median vs mean shift
    print("  Checking B+C -> A Corner outlier stats (Z-only):")
    def gen_inv(rk, lbl):
        room = Room(rk); obs = get_room_obstacles(room); est = Multilateration3DEstimator(room)
        rb = rev["room_benchmarks_2x3"][rk]
        anc = np.array(rb["corner_anchors"] if lbl == "corner_staggered" else rb["ceil_anchors"])
        tr_pts = sample_obstacle_free_targets(room, obs, n_targets=300, seed=3001)
        te_pts = sample_obstacle_free_targets(room, obs, n_targets=120, seed=3002)
        def gs(pts, seed):
            rng = np.random.default_rng(seed)
            ep, dd, rr, gd, hd, vd = [], [], [], [], [], []
            for t in pts:
                m, _ = generate_nlos_measurements(anc, t, obs, noise_sigma=0.05, rng=rng)
                res = est.estimate(anc, m, true_pos=t, enforce_bounds=True)
                ep.append(res.estimated_pos); dd.append(m); rr.append(res.residuals)
                g = min(res.gdop, 100.0) if np.isfinite(res.gdop) else 100.0
                v = min(res.vdop, 100.0) if np.isfinite(res.vdop) else 100.0
                gd.append(g); vd.append(v); hd.append(np.sqrt(max(0.0, g**2 - v**2)))
            ep = np.array(ep)
            return extract_physics_features(ep, np.array(dd), np.array(rr), np.array(gd), np.array(hd), np.array(vd), None), ep, pts
        return gs(tr_pts, 4001), gs(te_pts, 4002)

    (Xb, eb, tb), _ = gen_inv("room_b", "corner_staggered")
    (Xc, ec, tc), _ = gen_inv("room_c", "corner_staggered")
    _, (Xa, ea, ta) = gen_inv("room_a", "corner_staggered")
    inv = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14]
    cx_m = PhysicsGuidedResidualCorrector(n_centers=45, gamma=0.06, ridge_alpha=5.0, seed=42)
    cx_m.fit(np.vstack([Xb[:, inv], Xc[:, inv]]), np.vstack([eb - tb, ec - tc]))
    pa = cx_m.correct(ea, Xa[:, inv], bounds=((0, 10), (0, 10), (0, Room("room_a").height)), correct_z_only=True)
    ez1 = np.abs(ea[:, 2] - ta[:, 2]); ez2 = np.abs(pa[:, 2] - ta[:, 2])
    outlier_check = {
        "stage1_z_median": round(float(np.median(ez1)), 4),
        "stage2_z_median": round(float(np.median(ez2)), 4),
        "stage1_z_p95": round(float(np.percentile(ez1, 95)), 4),
        "stage2_z_p95": round(float(np.percentile(ez2, 95)), 4),
        "stage1_z_max": round(float(np.max(ez1)), 4),
        "stage2_z_max": round(float(np.max(ez2)), 4),
    }
    print("  Corner B+C->A Z stats:", outlier_check)

    # 6. Higher-budget NFE = 2,000 check on Room A (pop=20, max_iter=99, 3 seeds)
    print("\n=== [6/6] Higher-Budget Check (Room A, NFE = 2,000, 3 seeds) ===")
    room_a = Room("room_a"); obs_a = get_room_obstacles(room_a)
    raw_g = room_a.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.45)
    tr_g = np.array([p for p in raw_g if not any(o.contains_point(p, 0.12) for o in obs_a)])
    val_a = sample_obstacle_free_targets(room_a, obs_a, n_targets=60, seed=2026)
    opt_a = AnchorOptimizer(room_a, n_anchors=8)
    cof_a = lambda x: opt_a.evaluate_cof_gdop_objective(x, tr_g, obstacles=obs_a, lambda_vdop=0.65, lambda_p95=0.25, lambda_nlos=4.0, lambda_mount=0.50)

    nfe2k = {}
    for name in ("de_cof", "pso_cof", "depso_cof"):
        objs, rmses = [], []
        for s in (11, 22, 33):
            if name == "de_cof":
                anc, sc, meta = opt_a.optimize_de_cost(cof_a, pop_size=20, max_iter=99, seed=s)
            elif name == "pso_cof":
                anc, sc, meta = opt_a.optimize_particle_swarm_cost(cof_a, pop_size=20, max_iter=99, seed=s)
            else:
                anc, sc, meta = opt_a.optimize_hybrid_depso(training_targets=tr_g, obstacles=obs_a, cost_fn=cof_a, pop_size=20, max_iter=99, seed=s)
            rng = np.random.default_rng(777)
            e3 = [est_a.estimate(anc, generate_nlos_measurements(anc, t, obs_a, 0.05, rng)[0], true_pos=t, enforce_bounds=True).error_3d for t in val_a]
            objs.append(sc); rmses.append(float(np.sqrt(np.mean(np.square(e3)))))
        nfe2k[name] = {
            "nfe": meta["function_evaluations"],
            "obj_mean": round(float(np.mean(objs)), 4),
            "obj_std": round(float(np.std(objs, ddof=1)), 4),
            "rmse_3d_mean": round(float(np.mean(rmses)), 4),
            "rmse_3d_std": round(float(np.std(rmses, ddof=1)), 4),
        }
        print(f"  NFE=2000 {name:10s}: obj={nfe2k[name]['obj_mean']:.3f}±{nfe2k[name]['obj_std']:.3f} | rmse={nfe2k[name]['rmse_3d_mean']:.3f}±{nfe2k[name]['rmse_3d_std']:.3f}")

    out = {
        "holm_bonferroni_table10": holm_map,
        "training_grid_K": k_counts,
        "crn_noise_sweep": crn_results,
        "stagger_diagnostic": stagger_diag,
        "stage2_baselines": s2_baselines,
        "cross_room_corner_outlier_stats": outlier_check,
        "room_a_nfe_2000": nfe2k,
        "runtime_seconds": round(time.time() - t0, 2),
    }
    out_path = REPO_ROOT / "data" / "targeted_review_checks.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"\nDONE in {out['runtime_seconds']}s -> Saved {out_path}")


if __name__ == "__main__":
    main()
