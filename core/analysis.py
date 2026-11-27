"""
3D Indoor Localization: Statistical Analysis, Ablation Studies, and Sensitivity Testing.
Implements multi-trial evaluation, confidence intervals, paired statistical hypothesis testing
(Wilcoxon signed-rank and paired t-test), regional error stratification, leave-one-out ablation,
and coordinate perturbation sensitivity.
"""

import time
from typing import Dict, List, Optional, Tuple
import numpy as np
from scipy import stats
from core.geometry import Room
from core.estimator import Multilateration3DEstimator, EstimationResult
from core.simulation import generate_measurements


def compute_bootstrap_ci(
    data: np.ndarray,
    stat_fn=np.mean,
    n_bootstraps: int = 1000,
    ci_level: float = 0.95,
    seed: Optional[int] = 42,
) -> Tuple[float, float]:
    """Computes percentile bootstrap confidence interval for a 1D sample array."""
    data = np.asarray(data, dtype=np.float64)
    if len(data) == 0:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    n = len(data)
    boot_stats = np.empty(n_bootstraps)
    for b in range(n_bootstraps):
        sample = rng.choice(data, size=n, replace=True)
        boot_stats[b] = stat_fn(sample)
    alpha = (1.0 - ci_level) / 2.0
    low = float(np.percentile(boot_stats, 100.0 * alpha))
    high = float(np.percentile(boot_stats, 100.0 * (1.0 - alpha)))
    return (low, high)


def evaluate_configuration(
    room: Room,
    anchors: np.ndarray,
    test_targets: np.ndarray,
    noise_sigma: float = 0.05,
    seed: Optional[int] = 42,
) -> dict:
    """
    Evaluates a specific anchor arrangement over a set of validation/test target positions.
    Returns comprehensive metrics including mean, median, RMSE, percentiles, and failure rate.
    """
    estimator = Multilateration3DEstimator(room)
    anchors = np.asarray(anchors, dtype=np.float64)
    n_targets = len(test_targets)

    errors_3d = []
    errors_h = []
    errors_v = []
    gdops = []
    vdops = []
    failed_count = 0
    failure_reasons = []
    sample_records = []

    start_time = time.perf_counter()

    for idx, target in enumerate(test_targets):
        # Target-specific deterministic seed derived from base seed + index
        trial_seed = (seed * 10007 + idx) if seed is not None else None
        measured, true_d, noise = generate_measurements(target, anchors, noise_sigma, seed=trial_seed)

        res: EstimationResult = estimator.estimate(
            anchors=anchors,
            measured_distances=measured,
            true_pos=target,
        )

        region = room.classify_target_region(target)

        if not res.success or res.error_3d > 20.0 or not np.isfinite(res.error_3d):
            failed_count += 1
            failure_reasons.append(res.failure_reason if res.failure_reason else "Error exceeded threshold")
            # Cap failed error for robust stats if finite, else omit from mean error
            err_val = min(res.error_3d, 25.0) if np.isfinite(res.error_3d) else 25.0
        else:
            err_val = res.error_3d

        errors_3d.append(err_val)
        errors_h.append(res.error_horizontal if np.isfinite(res.error_horizontal) else 25.0)
        errors_v.append(res.error_vertical if np.isfinite(res.error_vertical) else 25.0)
        gdops.append(res.gdop if np.isfinite(res.gdop) else 999.0)
        vdops.append(res.vdop if np.isfinite(res.vdop) else 999.0)

        sample_records.append({
            "target_idx": idx,
            "true_pos": [round(float(v), 4) for v in target],
            "estimated_pos": [round(float(v), 4) for v in res.estimated_pos],
            "error_3d": round(float(err_val), 4),
            "error_horizontal": round(float(res.error_horizontal), 4),
            "error_vertical": round(float(res.error_vertical), 4),
            "gdop": round(float(res.gdop), 2) if np.isfinite(res.gdop) else 999.0,
            "vdop": round(float(res.vdop), 2) if np.isfinite(res.vdop) else 999.0,
            "region": region,
            "success": res.success,
        })

    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    err_arr = np.array(errors_3d, dtype=np.float64)
    h_arr = np.array(errors_h, dtype=np.float64)
    v_arr = np.array(errors_v, dtype=np.float64)
    gdop_arr = np.array(gdops, dtype=np.float64)
    vdop_arr = np.array(vdops, dtype=np.float64)

    mean_err = float(np.mean(err_arr))
    median_err = float(np.median(err_arr))
    rmse = float(np.sqrt(np.mean(err_arr ** 2)))
    std_err = float(np.std(err_arr))
    p90 = float(np.percentile(err_arr, 90))
    p95 = float(np.percentile(err_arr, 95))
    max_err = float(np.max(err_arr))
    fail_rate = (failed_count / n_targets) * 100.0

    mean_ci = compute_bootstrap_ci(err_arr, np.mean, seed=seed)
    rmse_ci = compute_bootstrap_ci(err_arr, lambda x: np.sqrt(np.mean(x ** 2)), seed=seed)

    # Regional error breakdown
    regions = ["interior", "wall", "corner", "floor", "ceiling"]
    regional_breakdown = {}
    for r in regions:
        r_errs = [s["error_3d"] for s in sample_records if s["region"] == r]
        if r_errs:
            regional_breakdown[r] = {
                "count": len(r_errs),
                "mean_error": round(float(np.mean(r_errs)), 4),
                "rmse": round(float(np.sqrt(np.mean(np.array(r_errs) ** 2))), 4),
            }
        else:
            regional_breakdown[r] = {"count": 0, "mean_error": 0.0, "rmse": 0.0}

    return {
        "n_targets": n_targets,
        "n_anchors": len(anchors),
        "noise_sigma": noise_sigma,
        "mean_error": round(mean_err, 4),
        "median_error": round(median_err, 4),
        "rmse": round(rmse, 4),
        "std_error": round(std_err, 4),
        "p90_error": round(p90, 4),
        "p95_error": round(p95, 4),
        "max_error": round(max_err, 4),
        "failed_count": failed_count,
        "failed_rate_percent": round(fail_rate, 2),
        "mean_h_error": round(float(np.mean(h_arr)), 4),
        "mean_v_error": round(float(np.mean(v_arr)), 4),
        "mean_gdop": round(float(np.mean(gdop_arr[gdop_arr < 500])), 2) if np.any(gdop_arr < 500) else 999.0,
        "mean_vdop": round(float(np.mean(vdop_arr[vdop_arr < 500])), 2) if np.any(vdop_arr < 500) else 999.0,
        "mean_ci_95": [round(mean_ci[0], 4), round(mean_ci[1], 4)],
        "rmse_ci_95": [round(rmse_ci[0], 4), round(rmse_ci[1], 4)],
        "elapsed_time_ms": round(elapsed_ms, 2),
        "regional_breakdown": regional_breakdown,
        "samples": sample_records,
    }


def paired_strategy_comparison(
    errors_baseline: np.ndarray,
    errors_candidate: np.ndarray,
    baseline_name: str = "Baseline",
    candidate_name: str = "Candidate",
) -> dict:
    """
    Performs rigorous paired statistical comparison between two strategies
    evaluated on identical target test positions.
    Computes:
    - Mean difference and percentage delta
    - Paired Student's t-test (parametric)
    - Wilcoxon signed-rank test (non-parametric, robust to non-normal errors)
    - Cohen's d effect size
    - Defensible scientific interpretation without overclaiming.
    """
    b = np.asarray(errors_baseline, dtype=np.float64)
    c = np.asarray(errors_candidate, dtype=np.float64)
    diff = c - b  # negative means candidate is better (lower error)

    n = len(diff)
    mean_diff = float(np.mean(diff))
    mean_b = float(np.mean(b))
    pct_change = (mean_diff / mean_b * 100.0) if mean_b > 1e-6 else 0.0

    # Paired t-test
    try:
        t_stat, p_val_t = stats.ttest_rel(c, b)
        t_stat = float(t_stat)
        p_val_t = float(p_val_t)
    except Exception:
        t_stat, p_val_t = 0.0, 1.0

    # Wilcoxon signed-rank test
    try:
        # Check if all differences are zero
        if np.allclose(diff, 0):
            w_stat, p_val_w = 0.0, 1.0
        else:
            res_w = stats.wilcoxon(c, b, zero_method="wilcox")
            w_stat = float(res_w.statistic)
            p_val_w = float(res_w.pvalue)
    except Exception:
        w_stat, p_val_w = 0.0, 1.0

    # Cohen's d for paired samples: mean(diff) / std(diff)
    std_diff = float(np.std(diff, ddof=1)) if n > 1 else 1.0
    cohens_d = (mean_diff / std_diff) if std_diff > 1e-9 else 0.0

    # Defensible scientific explanation
    is_significant = (p_val_w < 0.05)
    if is_significant:
        direction = "significantly superior (lower error)" if mean_diff < 0 else "significantly inferior (higher error)"
        verdict = f"{candidate_name} is {direction} compared to {baseline_name} (Wilcoxon p = {p_val_w:.4e}, Cohen's d = {cohens_d:.2f})."
    else:
        verdict = f"No statistically significant difference detected between {candidate_name} and {baseline_name} (Wilcoxon p = {p_val_w:.4f} >= 0.05)."

    return {
        "baseline_name": baseline_name,
        "candidate_name": candidate_name,
        "n_paired_samples": n,
        "mean_difference_m": round(mean_diff, 4),
        "percentage_change": round(pct_change, 2),
        "paired_t_statistic": round(t_stat, 3),
        "paired_t_pvalue": round(p_val_t, 5),
        "wilcoxon_statistic": round(w_stat, 3),
        "wilcoxon_pvalue": round(p_val_w, 5),
        "cohens_d": round(cohens_d, 3),
        "statistically_significant": is_significant,
        "scientific_interpretation": verdict,
    }


def run_ablation_study(
    room: Room,
    anchors: np.ndarray,
    test_targets: np.ndarray,
    noise_sigma: float = 0.05,
    seed: Optional[int] = 42,
) -> dict:
    """
    Leave-One-Out Anchor Ablation Study:
    Measures the exact impact of removing each anchor (N -> N-1).
    Reveals anchor importance, sensitivity, and structural redundancy.
    """
    anchors = np.asarray(anchors, dtype=np.float64)
    N = len(anchors)

    # Baseline evaluation with all N anchors
    baseline_eval = evaluate_configuration(room, anchors, test_targets, noise_sigma, seed)
    base_rmse = baseline_eval["rmse"]
    base_gdop = baseline_eval["mean_gdop"]

    ablation_results = []

    for i in range(N):
        if N <= 4:
            # Cannot remove anchor if N=4 because 3D localization becomes underdetermined
            ablation_results.append({
                "removed_anchor_idx": i,
                "anchor_coord": [round(float(v), 3) for v in anchors[i]],
                "new_rmse": None,
                "delta_rmse": None,
                "new_gdop": None,
                "status": "Skipped: 3D multilateration mathematically requires >= 4 anchors.",
            })
            continue

        # Create subset without anchor i
        subset_anchors = np.delete(anchors, i, axis=0)
        sub_eval = evaluate_configuration(room, subset_anchors, test_targets, noise_sigma, seed)
        sub_rmse = sub_eval["rmse"]
        sub_gdop = sub_eval["mean_gdop"]
        delta_rmse = sub_rmse - base_rmse

        ablation_results.append({
            "removed_anchor_idx": i,
            "anchor_coord": [round(float(v), 3) for v in anchors[i]],
            "new_rmse": round(sub_rmse, 4),
            "delta_rmse": round(delta_rmse, 4),
            "new_gdop": round(sub_gdop, 2),
            "impact_level": "Critical" if delta_rmse > 0.15 else ("Moderate" if delta_rmse > 0.03 else "Redundant"),
        })

    return {
        "baseline_rmse": base_rmse,
        "baseline_gdop": base_gdop,
        "n_anchors": N,
        "ablations": ablation_results,
    }


def run_coordinate_sensitivity_study(
    room: Room,
    anchors: np.ndarray,
    test_targets: np.ndarray,
    delta_perturb: float = 0.10,  # 10 cm perturbation
    noise_sigma: float = 0.05,
    seed: Optional[int] = 42,
) -> dict:
    """
    Sensitivity Analysis:
    Perturbs individual anchor coordinates by +/- delta to evaluate geometric stability.
    """
    anchors = np.asarray(anchors, dtype=np.float64)
    N = len(anchors)

    base_eval = evaluate_configuration(room, anchors, test_targets, noise_sigma, seed)
    base_rmse = base_eval["rmse"]

    sensitivities = []

    for i in range(N):
        coord_sens = {}
        for axis_idx, axis_name in enumerate(["x", "y", "z"]):
            # Positive perturbation
            perturbed_pos = anchors.copy()
            perturbed_pos[i, axis_idx] += delta_perturb
            perturbed_pos[i] = room.clamp(perturbed_pos[i], margin=0.1)
            eval_pos = evaluate_configuration(room, perturbed_pos, test_targets, noise_sigma, seed)

            # Negative perturbation
            perturbed_neg = anchors.copy()
            perturbed_neg[i, axis_idx] -= delta_perturb
            perturbed_neg[i] = room.clamp(perturbed_neg[i], margin=0.1)
            eval_neg = evaluate_configuration(room, perturbed_neg, test_targets, noise_sigma, seed)

            # Numerical gradient d(RMSE)/d(coord)
            grad = (eval_pos["rmse"] - eval_neg["rmse"]) / (2 * delta_perturb)
            coord_sens[axis_name] = {
                "gradient": round(float(grad), 4),
                "pos_rmse": round(float(eval_pos["rmse"]), 4),
                "neg_rmse": round(float(eval_neg["rmse"]), 4),
            }

        sensitivities.append({
            "anchor_idx": i,
            "anchor_coord": [round(float(v), 3) for v in anchors[i]],
            "sensitivity": coord_sens,
        })

    return {
        "baseline_rmse": base_rmse,
        "perturbation_delta_m": delta_perturb,
        "anchor_sensitivities": sensitivities,
    }
