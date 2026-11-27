"""
Unit and integration tests for Anchor Placement Optimization.
"""

import pytest
import numpy as np
from core.geometry import Room
from core.optimizer import AnchorOptimizer
from core.simulation import AnchorPlacementGenerator


def test_optimizer_bounds_enforcement():
    """Verifies that optimized anchor coordinates strictly respect room boundary constraints."""
    room = Room("room_a")
    optimizer = AnchorOptimizer(room, n_anchors=4)

    training_targets = room.sample_grid_targets(nx=2, ny=2, nz=2, margin=0.5)
    opt_anchors, score, meta = optimizer.optimize_differential_evolution(
        training_targets=training_targets,
        max_iter=10,
        pop_size=6,
        seed=42,
    )

    assert opt_anchors.shape == (4, 3)
    for a in opt_anchors:
        assert room.contains(a, margin=1e-3), f"Anchor {a} escaped room boundaries!"
        assert 0.0 <= a[0] <= room.length
        assert 0.0 <= a[1] <= room.width
        assert 0.0 <= a[2] <= room.height


def test_optimizer_improves_or_matches_random():
    """
    Verifies that optimization yields lower (or at least equal) average GDOP
    compared to a poor or naive random placement on the training target set.
    """
    room = Room("room_a")
    optimizer = AnchorOptimizer(room, n_anchors=4)

    training_targets = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.4)

    # Clustered / poor baseline
    clustered_anchors = AnchorPlacementGenerator.generate(room, "deliberate_clustered", n_anchors=4, seed=99)
    clustered_score = optimizer.evaluate_gdop_objective(clustered_anchors.flatten(), training_targets)

    # Run short optimization
    opt_anchors, opt_score, _ = optimizer.optimize_differential_evolution(
        training_targets=training_targets,
        max_iter=15,
        pop_size=8,
        seed=42,
    )

    assert opt_score < clustered_score, f"Optimized score {opt_score} was not better than clustered {clustered_score}"
