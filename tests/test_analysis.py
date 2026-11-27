"""
Unit and integration tests for Statistical Analysis, Ablation, and Paired Comparisons.
"""

import pytest
import numpy as np
from core.geometry import Room
from core.simulation import AnchorPlacementGenerator
from core.analysis import (
    evaluate_configuration,
    paired_strategy_comparison,
    run_ablation_study,
    run_coordinate_sensitivity_study,
    compute_bootstrap_ci,
)


def test_evaluate_configuration_metrics():
    """Verifies that evaluate_configuration produces all statistical metrics."""
    room = Room("room_a")
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=6)
    targets = room.sample_uniform_targets(25, seed=42)

    eval_res = evaluate_configuration(room, anchors, targets, noise_sigma=0.05, seed=42)

    assert "mean_error" in eval_res
    assert "median_error" in eval_res
    assert "rmse" in eval_res
    assert "std_error" in eval_res
    assert "p90_error" in eval_res
    assert "p95_error" in eval_res
    assert "max_error" in eval_res
    assert "failed_count" in eval_res
    assert "mean_ci_95" in eval_res
    assert "rmse_ci_95" in eval_res
    assert "regional_breakdown" in eval_res
    assert eval_res["rmse"] >= eval_res["mean_error"]  # Mathematical property of RMSE vs mean


def test_bootstrap_ci():
    """Verifies bootstrap confidence interval computation."""
    data = np.random.normal(loc=1.0, scale=0.1, size=100)
    low, high = compute_bootstrap_ci(data, np.mean, n_bootstraps=500, ci_level=0.95, seed=42)
    assert low < high
    assert 0.8 < low < 1.2
    assert 0.8 < high < 1.2


def test_paired_statistical_comparison():
    """Verifies paired Wilcoxon and t-test calculation."""
    # Clearly superior candidate
    baseline_errs = np.array([0.5, 0.6, 0.55, 0.7, 0.65, 0.58, 0.62, 0.59])
    candidate_errs = np.array([0.1, 0.15, 0.12, 0.18, 0.14, 0.11, 0.13, 0.12])

    comp = paired_strategy_comparison(baseline_errs, candidate_errs, "Baseline", "Candidate")

    assert comp["mean_difference_m"] < 0  # Candidate has lower error
    assert comp["wilcoxon_pvalue"] < 0.05
    assert comp["statistically_significant"] is True
    assert "superior" in comp["scientific_interpretation"]


def test_ablation_study():
    """Verifies leave-one-out ablation logic."""
    room = Room("room_a")
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=6)
    targets = room.sample_uniform_targets(15, seed=42)

    ablation = run_ablation_study(room, anchors, targets, noise_sigma=0.05, seed=42)

    assert len(ablation["ablations"]) == 6
    for a in ablation["ablations"]:
        assert a["new_rmse"] is not None
        assert "impact_level" in a


def test_coordinate_sensitivity_study():
    """Verifies coordinate perturbation sensitivity study."""
    room = Room("room_a")
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=4)
    targets = room.sample_uniform_targets(15, seed=42)

    sens = run_coordinate_sensitivity_study(room, anchors, targets, delta_perturb=0.1, noise_sigma=0.05, seed=42)

    assert len(sens["anchor_sensitivities"]) == 4
    for a_sens in sens["anchor_sensitivities"]:
        assert "x" in a_sens["sensitivity"]
        assert "y" in a_sens["sensitivity"]
        assert "z" in a_sens["sensitivity"]
