"""
API Integration and End-to-End Tests for FastAPI Server.
Verifies all REST endpoints directly without external HTTP client dependencies.
"""

import pytest
from api.server import (
    get_presets,
    get_default_anchors,
    simulate_single,
    run_experiment,
    run_ablation,
    run_sensitivity,
    export_data,
)
from api.models import (
    SingleSimulateRequest,
    ExperimentRequest,
    AblationRequest,
    SensitivityRequest,
    ExportRequest,
)


def test_get_presets():
    """Verifies presets endpoint returns room definitions and fixed 9 ft height."""
    data = get_presets()
    assert abs(data["fixed_height_meters"] - 2.7432) < 1e-4
    assert data["fixed_height_feet"] == 9.0
    assert "room_a" in data["rooms"]
    assert "room_b" in data["rooms"]
    assert "room_c" in data["rooms"]
    assert "vertically_distributed" in data["strategies"]
    assert "deliberate_coplanar" in data["strategies"]


def test_get_default_anchors():
    """Verifies default anchor generation for room and strategy."""
    data = get_default_anchors(room_id="room_a", strategy_id="corner_based", n_anchors=6)
    assert data["n_anchors"] == 6
    assert len(data["anchors"]) == 6


def test_simulate_single():
    """Verifies single target position estimation endpoint."""
    req = SingleSimulateRequest(
        room_id="room_a",
        anchors=[
            [1.0, 1.0, 0.4],
            [9.0, 1.0, 2.5],
            [1.0, 9.0, 2.5],
            [9.0, 9.0, 0.4],
        ],
        target=[5.0, 5.0, 1.37],
        noise_sigma=0.0,
        seed=42,
    )
    data = simulate_single(req)
    assert data["estimation"]["success"] is True
    assert data["estimation"]["error_3d"] < 1e-3


def test_experiment_batch():
    """Verifies batch experiment endpoint."""
    req = ExperimentRequest(
        room_id="room_a",
        strategy_id="corner_based",
        anchors=[
            [1.0, 1.0, 0.4],
            [9.0, 1.0, 2.5],
            [1.0, 9.0, 2.5],
            [9.0, 9.0, 0.4],
        ],
        n_targets=20,
        target_sampling="uniform",
        noise_sigma=0.05,
        seed=42,
    )
    data = run_experiment(req)
    assert "rmse" in data
    assert "mean_error" in data
    assert len(data["samples"]) == 20


def test_ablation_endpoint():
    """Verifies ablation endpoint."""
    req = AblationRequest(
        room_id="room_a",
        anchors=[
            [1.0, 1.0, 0.4],
            [9.0, 1.0, 2.5],
            [1.0, 9.0, 2.5],
            [9.0, 9.0, 0.4],
            [5.0, 5.0, 1.5],
        ],
        noise_sigma=0.05,
        seed=42,
    )
    data = run_ablation(req)
    assert len(data["ablations"]) == 5


def test_sensitivity_endpoint():
    """Verifies sensitivity endpoint."""
    req = SensitivityRequest(
        room_id="room_a",
        anchors=[
            [1.0, 1.0, 0.4],
            [9.0, 1.0, 2.5],
            [1.0, 9.0, 2.5],
            [9.0, 9.0, 0.4],
        ],
        delta_perturb=0.1,
        noise_sigma=0.05,
        seed=42,
    )
    data = run_sensitivity(req)
    assert len(data["anchor_sensitivities"]) == 4


def test_export_endpoint():
    """Verifies data export endpoint for JSON and CSV."""
    req_json = ExportRequest(
        format="json",
        experiment_data={"test_metric": 123.45},
    )
    res_json = export_data(req_json)
    assert "123.45" in res_json.body.decode("utf-8")

    req_csv = ExportRequest(
        format="csv_samples",
        experiment_data={
            "room": {"name": "Room A", "length_m": 10, "width_m": 10, "height_m": 2.7432},
            "samples": [
                {
                    "target_idx": 1,
                    "region": "interior",
                    "true_pos": [5, 5, 1],
                    "estimated_pos": [5.01, 5.02, 1.01],
                    "error_3d": 0.02,
                    "error_horizontal": 0.015,
                    "error_vertical": 0.01,
                    "gdop": 2.1,
                    "vdop": 1.2,
                    "success": True,
                }
            ],
        },
    )
    res_csv = export_data(req_csv)
    assert "target_id,region" in res_csv.body.decode("utf-8")
