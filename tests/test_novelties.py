"""
Unit tests verifying the 3 implemented novelties:
1. Adaptive Hybrid DE-PSO (A-DEPSO) with equal-NFE parity and boundary enforcement.
2. Ray-AABB Obstacle NLOS Model & COF-GDOP multi-objective fitness.
3. Physics-Guided Regularized Residual Bias Corrector (zero data leakage).
"""

import numpy as np
from core.geometry import Room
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


def test_slab_ray_aabb_intersection():
    box = ObstacleBox("b1", "Test Pillar", "concrete", (4.0, 4.0, 0.0), (6.0, 6.0, 2.7), 0.5, 0.1)
    assert box.intersects_segment(np.array([1.0, 5.0, 1.0]), np.array([9.0, 5.0, 1.0])) is True
    assert box.intersects_segment(np.array([1.0, 1.0, 1.0]), np.array([9.0, 1.0, 1.0])) is False


def test_hybrid_depso_bounds_and_nfe_parity():
    room = Room("room_a")
    obstacles = get_room_obstacles(room)
    train_pts = sample_obstacle_free_targets(room, obstacles, n_targets=12, seed=7)
    opt = AnchorOptimizer(room, n_anchors=6)
    pop_size, max_iter = 10, 6

    anc, score, meta = opt.optimize_hybrid_depso(
        training_targets=train_pts,
        obstacles=obstacles,
        pop_size=pop_size,
        max_iter=max_iter,
        seed=42,
    )
    assert anc.shape == (6, 3)
    assert meta["function_evaluations"] == pop_size * (max_iter + 1)
    assert np.isfinite(score)
    for a in anc:
        assert room.contains(a, margin=1e-3)
    assert len(meta["convergence_history"]) == max_iter + 1
    assert meta["convergence_history"][-1] <= meta["convergence_history"][0]


def test_mounting_penalty():
    room = Room("room_a")
    wall_anc = np.array([[0.3, 0.3, 0.4], [9.7, 0.3, 2.5], [0.3, 9.7, 2.5], [9.7, 9.7, 0.4]])
    center_anc = np.array([[5.0, 5.0, 1.5], [4.0, 5.0, 1.5], [6.0, 5.0, 1.5], [5.0, 4.0, 1.5]])
    assert anchor_mounting_penalty(wall_anc, room, wall_tolerance_m=0.5) == 0.0
    assert anchor_mounting_penalty(center_anc, room, wall_tolerance_m=0.5) > 3.0


def test_nlos_measurement_positive_bias():
    room = Room("room_a")
    obs = [ObstacleBox("b1", "Wall", "concrete", (4.0, 0.0, 0.0), (5.0, 10.0, 2.7), 0.60, 0.01)]
    anc = np.array([[1.0, 5.0, 1.5]])
    tgt = np.array([8.0, 5.0, 1.5])
    rng = np.random.default_rng(1)
    d, flags = generate_nlos_measurements(anc, tgt, obs, noise_sigma=0.01, rng=rng)
    assert bool(flags[0]) is True
    assert d[0] > 7.4


def test_physics_guided_corrector_reduces_systematic_bias():
    rng = np.random.default_rng(12)
    N = 120
    est = rng.uniform([1, 1, 0.5], [9, 9, 2.2], size=(N, 3))
    dists = rng.uniform(2, 8, size=(N, 4))
    resids = rng.normal(0, 0.05, size=(N, 4))
    gdop = rng.uniform(1.5, 4.0, size=N)
    hdop = gdop * 0.6
    vdop = gdop * 0.8
    # Inject systematic Z bias proportional to vdop
    true_pos = est.copy()
    true_pos[:, 2] -= 0.15 * vdop
    X = extract_physics_features(est, dists, resids, gdop, hdop, vdop)
    err = est - true_pos

    corr = PhysicsGuidedResidualCorrector(n_centers=15, gamma=0.05, ridge_alpha=1.0, seed=42)
    corr.fit(X[:80], err[:80])
    p_corr = corr.correct(est[80:], X[80:], correct_z_only=True)
    rmse_before = float(np.sqrt(np.mean((est[80:, 2] - true_pos[80:, 2]) ** 2)))
    rmse_after = float(np.sqrt(np.mean((p_corr[:, 2] - true_pos[80:, 2]) ** 2)))
    assert rmse_after < 0.5 * rmse_before
