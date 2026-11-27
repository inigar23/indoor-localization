"""
Unit and integration tests for Exact Reproducibility and Data Export.
"""

import json
import pytest
import numpy as np
from core.geometry import Room
from core.simulation import AnchorPlacementGenerator
from core.analysis import evaluate_configuration
from core.export import ExperimentExporter


def test_experiment_reproducibility():
    """
    CRITICAL RESEARCH TEST: Verifies that running two independent experiments
    with identical room, anchors, noise_sigma, and random seed yields
    100% BIT-FOR-BIT IDENTICAL errors, metrics, and estimates.
    """
    room = Room("room_a")
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=6)
    targets = room.sample_uniform_targets(20, seed=999)

    # Trial 1
    eval_1 = evaluate_configuration(room, anchors, targets, noise_sigma=0.08, seed=12345)

    # Trial 2
    eval_2 = evaluate_configuration(room, anchors, targets, noise_sigma=0.08, seed=12345)

    assert eval_1["rmse"] == eval_2["rmse"]
    assert eval_1["mean_error"] == eval_2["mean_error"]
    assert eval_1["median_error"] == eval_2["median_error"]
    assert eval_1["p95_error"] == eval_2["p95_error"]
    assert eval_1["max_error"] == eval_2["max_error"]
    assert len(eval_1["samples"]) == len(eval_2["samples"])

    for s1, s2 in zip(eval_1["samples"], eval_2["samples"]):
        assert s1["error_3d"] == s2["error_3d"]
        assert s1["estimated_pos"] == s2["estimated_pos"]


def test_export_json_and_csv():
    """Verifies that experiment results serialize cleanly to JSON and CSV."""
    room = Room("room_a")
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=4)
    targets = room.sample_uniform_targets(10, seed=42)

    eval_res = evaluate_configuration(room, anchors, targets, noise_sigma=0.05, seed=42)
    eval_res["room"] = room.to_dict()
    eval_res["strategy_name"] = "Corner-Based"

    # Export to JSON
    json_out = ExperimentExporter.to_json(eval_res)
    assert len(json_out) > 0
    parsed = json.loads(json_out)
    assert parsed["rmse"] == eval_res["rmse"]

    # Export to CSV samples
    csv_samples = ExperimentExporter.to_csv_samples(eval_res)
    assert "target_id" in csv_samples
    assert "error_3d_m" in csv_samples

    # Export to CSV summary
    csv_summary = ExperimentExporter.to_csv_summary([eval_res])
    assert "mean_error_m" in csv_summary
    assert "rmse_m" in csv_summary
