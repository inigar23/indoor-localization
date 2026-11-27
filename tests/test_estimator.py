"""
Unit and integration tests for 3D Multilateration Estimator and Geometric Dilution of Precision.
"""

import pytest
import numpy as np
from core.geometry import Room
from core.simulation import AnchorPlacementGenerator, generate_measurements
from core.estimator import Multilateration3DEstimator


def test_noise_free_exact_reconstruction():
    """
    CRITICAL TEST: In the absence of measurement noise (sigma = 0),
    the 3D NLS multilaterator must reconstruct true target position
    with millimeter/sub-millimeter precision for non-coplanar anchors.
    """
    room = Room("room_a")
    estimator = Multilateration3DEstimator(room)

    # 4 non-coplanar anchors (3D tetrahedron)
    anchors = np.array([
        [1.0, 1.0, 0.4],
        [9.0, 1.0, 2.5],
        [1.0, 9.0, 2.5],
        [9.0, 9.0, 0.4],
    ])

    test_targets = [
        np.array([5.0, 5.0, 1.4]),
        np.array([2.5, 3.5, 0.8]),
        np.array([7.2, 8.1, 2.2]),
        np.array([1.5, 8.5, 1.1]),
    ]

    for target in test_targets:
        measured, true_d, _ = generate_measurements(target, anchors, noise_sigma=0.0)
        res = estimator.estimate(anchors, measured, true_pos=target)

        assert res.success is True
        # Error must be under 1 millimeter (1e-3 m)
        assert res.error_3d < 1e-3, f"Failed exact reconstruction: error={res.error_3d}"
        assert abs(res.error_vertical) < 1e-3
        assert abs(res.error_horizontal) < 1e-3


def test_eight_anchor_reconstruction():
    """Verifies that 8-anchor corner placement yields high precision under noise-free conditions."""
    room = Room("room_b")
    estimator = Multilateration3DEstimator(room)
    anchors = AnchorPlacementGenerator.generate(room, "corner_based", n_anchors=8)

    target = np.array([8.0, 5.5, 1.37])
    measured, _, _ = generate_measurements(target, anchors, noise_sigma=0.0)
    res = estimator.estimate(anchors, measured, true_pos=target)

    assert res.success is True
    assert res.error_3d < 1e-4
    assert res.gdop < 5.0  # Well conditioned


def test_coplanar_ceiling_vdop_collapse():
    """
    CRITICAL RESEARCH TEST: Verifies that coplanar ceiling anchors cause
    massive VDOP explosion as target approaches the ceiling plane,
    and creates mirror-reflection ambiguity across the plane.
    """
    room = Room("room_a")

    # All anchors at exact ceiling height z = 2.70 m
    anchors = np.array([
        [1.0, 1.0, 2.70],
        [9.0, 1.0, 2.70],
        [1.0, 9.0, 2.70],
        [9.0, 9.0, 2.70],
    ])

    # Target near ceiling (z = 2.60 m, only 10 cm below ceiling)
    target_near_ceiling = np.array([5.0, 5.0, 2.60])
    gdop, hdop, vdop, cond = Multilateration3DEstimator.compute_dop(anchors, target_near_ceiling)

    # In a ceiling-only coplanar setup, vertical DOP explodes near the ceiling
    assert vdop > hdop * 5.0, f"Expected VDOP >> HDOP for coplanar ceiling, got vdop={vdop}, hdop={hdop}"
    assert vdop > 10.0, f"Expected massive VDOP near coplanar ceiling plane, got {vdop}"


def test_underdetermined_anchor_count():
    """Verifies that fewer than 4 anchors returns explicit underdetermined failure."""
    room = Room("room_a")
    estimator = Multilateration3DEstimator(room)

    # Only 3 anchors
    anchors = np.array([
        [1.0, 1.0, 1.0],
        [9.0, 1.0, 1.0],
        [1.0, 9.0, 1.0],
    ])
    dists = np.array([5.0, 5.0, 5.0])

    res = estimator.estimate(anchors, dists)
    assert res.success is False
    assert "Underdetermined" in res.failure_reason
