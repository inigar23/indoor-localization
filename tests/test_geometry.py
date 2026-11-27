"""
Unit and integration tests for Room Geometry and Boundary Constraints.
"""

import pytest
import numpy as np
from core.geometry import Room, ROOM_PRESETS, FIXED_ROOM_HEIGHT_METERS, FIXED_ROOM_HEIGHT_FEET


def test_fixed_room_height():
    """Verifies that room height is exactly 9 ft = 2.7432 m across all rooms."""
    assert abs(FIXED_ROOM_HEIGHT_METERS - 2.7432) < 1e-6
    assert abs(FIXED_ROOM_HEIGHT_FEET - 9.0) < 1e-6

    for preset_id in ["room_a", "room_b", "room_c"]:
        room = Room(preset_id)
        assert abs(room.height - 2.7432) < 1e-6
        assert abs(room.bounds[2][1] - 2.7432) < 1e-6


def test_room_presets_dimensions():
    """Verifies exact dimensions for Room A, B, and C."""
    room_a = Room("room_a")
    assert room_a.length == 10.0
    assert room_a.width == 10.0
    assert room_a.height == FIXED_ROOM_HEIGHT_METERS

    room_b = Room("room_b")
    assert room_b.length == 16.0
    assert room_b.width == 11.0
    assert room_b.height == FIXED_ROOM_HEIGHT_METERS

    room_c = Room("room_c")
    assert room_c.length == 17.0
    assert room_c.width == 11.0
    assert room_c.height == FIXED_ROOM_HEIGHT_METERS


def test_boundary_contains_and_clamping():
    """Verifies room contains() and clamp() operations."""
    room = Room("room_a")

    inside_pt = np.array([5.0, 5.0, 1.5])
    assert room.contains(inside_pt)

    outside_pt = np.array([12.0, -1.0, 3.5])
    assert not room.contains(outside_pt)

    clamped = room.clamp(outside_pt)
    assert clamped[0] == 10.0
    assert clamped[1] == 0.0
    assert clamped[2] == FIXED_ROOM_HEIGHT_METERS
    assert room.contains(clamped)


def test_target_sampling_coverage():
    """Verifies sampling routines produce valid targets inside room bounds."""
    room = Room("room_b")

    # Uniform sampling
    targets_u = room.sample_uniform_targets(50, seed=123)
    assert targets_u.shape == (50, 3)
    for pt in targets_u:
        assert room.contains(pt)

    # Grid sampling
    targets_g = room.sample_grid_targets(nx=4, ny=3, nz=3)
    assert targets_g.shape == (36, 3)
    for pt in targets_g:
        assert room.contains(pt)

    # Stratified sampling
    targets_s, labels = room.sample_stratified_targets(
        n_interior=10, n_wall=10, n_corner=5, n_floor=5, n_ceiling=5, seed=42
    )
    assert len(targets_s) == 35
    assert len(labels) == 35
    for pt in targets_s:
        assert room.contains(pt)


def test_classify_target_region():
    """Verifies spatial region classifier for interior, wall, corner, floor, ceiling."""
    room = Room("room_a")

    # Center interior
    assert room.classify_target_region(np.array([5.0, 5.0, 1.37])) == "interior"

    # Near floor
    assert room.classify_target_region(np.array([5.0, 5.0, 0.1])) == "floor"

    # Near ceiling
    assert room.classify_target_region(np.array([5.0, 5.0, 2.65])) == "ceiling"

    # Near wall
    assert room.classify_target_region(np.array([0.2, 5.0, 1.37])) == "wall"

    # Near corner
    assert room.classify_target_region(np.array([0.2, 0.2, 0.1])) == "corner"
