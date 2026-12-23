"""
3D Indoor Localization: Physical Obstacles and Ray-AABB NLOS Propagation Model.
Models concrete pillars, shelving racks, and partitions as 3D axis-aligned bounding boxes (AABBs),
computes exact slab-method line-of-sight intersections, and injects realistic positive NLOS
ranging bias typical of UWB multipath/attenuation through indoor obstructions.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np
from core.geometry import Room


@dataclass(frozen=True)
class ObstacleBox:
    """3D Axis-Aligned Bounding Box (AABB) representing a physical indoor obstacle."""
    obstacle_id: str
    name: str
    material: str  # e.g., "concrete", "metal_rack", "partition"
    min_pt: Tuple[float, float, float]  # (xmin, ymin, zmin) in metres
    max_pt: Tuple[float, float, float]  # (xmax, ymax, zmax) in metres
    nlos_bias_m: float = 0.40           # Typical positive UWB excess delay bias (m)
    nlos_sigma_extra_m: float = 0.12    # Additional ranging std dev under NLOS (m)

    def contains_point(self, pt: np.ndarray, margin: float = 0.05) -> bool:
        """Returns True if point lies inside (or within margin of) the obstacle."""
        return (
            (self.min_pt[0] - margin <= pt[0] <= self.max_pt[0] + margin)
            and (self.min_pt[1] - margin <= pt[1] <= self.max_pt[1] + margin)
            and (self.min_pt[2] - margin <= pt[2] <= self.max_pt[2] + margin)
        )

    def intersects_segment(self, p0: np.ndarray, p1: np.ndarray) -> bool:
        """
        Exact slab-method 3D segment-AABB intersection test.
        Returns True if the line segment from p0 (anchor) to p1 (target) passes through the box.
        """
        d = p1 - p0
        tmin, tmax = 0.0, 1.0
        for axis in range(3):
            if abs(d[axis]) < 1e-12:
                if p0[axis] < self.min_pt[axis] or p0[axis] > self.max_pt[axis]:
                    return False
            else:
                inv_d = 1.0 / d[axis]
                t1 = (self.min_pt[axis] - p0[axis]) * inv_d
                t2 = (self.max_pt[axis] - p0[axis]) * inv_d
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return False
        return True

    def to_dict(self) -> dict:
        return {
            "id": self.obstacle_id,
            "name": self.name,
            "material": self.material,
            "min_pt": list(self.min_pt),
            "max_pt": list(self.max_pt),
            "nlos_bias_m": self.nlos_bias_m,
            "nlos_sigma_extra_m": self.nlos_sigma_extra_m,
        }


def get_room_obstacles(room: Room) -> List[ObstacleBox]:
    """
    Returns realistic indoor obstacle layouts scaled to each standardized room preset
    (Room A: 10x10 m, Room B: 16x11 m, Room C: 17x11 m, all H = 2.7432 m).
    Obstacles are placed specifically to create asymmetric NLOS shadowing that blinds
    naive corner-only anchor placements.
    """
    H = room.height
    if room.preset_id == "room_a":
        return [
            ObstacleBox("obs_pillar_sw", "Corner Structural Pillar (SW)", "concrete", (1.0, 1.0, 0.0), (2.2, 2.2, H), 0.55, 0.14),
            ObstacleBox("obs_pillar_ne", "Corner Structural Pillar (NE)", "concrete", (7.8, 7.8, 0.0), (9.0, 9.0, H), 0.55, 0.14),
            ObstacleBox("obs_rack_mid", "Central Metal Shelving Rack", "metal_rack", (4.3, 2.6, 0.0), (5.7, 6.2, 2.15), 0.45, 0.12),
        ]
    elif room.preset_id == "room_b":
        return [
            ObstacleBox("obs_pillar_1", "Structural Column A", "concrete", (1.2, 1.2, 0.0), (2.4, 2.4, H), 0.55, 0.14),
            ObstacleBox("obs_pillar_2", "Structural Column B", "concrete", (13.6, 8.6, 0.0), (14.8, 9.8, H), 0.55, 0.14),
            ObstacleBox("obs_rack_1", "Warehouse Rack West", "metal_rack", (5.2, 2.4, 0.0), (6.4, 7.8, 2.20), 0.45, 0.12),
            ObstacleBox("obs_rack_2", "Warehouse Rack East", "metal_rack", (10.0, 3.2, 0.0), (11.2, 8.4, 2.20), 0.45, 0.12),
        ]
    else:
        return [
            ObstacleBox("obs_pillar_1", "Corridor Pillar SW", "concrete", (1.2, 1.0, 0.0), (2.5, 2.3, H), 0.55, 0.14),
            ObstacleBox("obs_pillar_2", "Corridor Pillar NE", "concrete", (14.5, 8.7, 0.0), (15.8, 10.0, H), 0.55, 0.14),
            ObstacleBox("obs_part_1", "Partition Wall West", "concrete", (5.6, 0.0, 0.0), (6.2, 6.6, 2.35), 0.50, 0.13),
            ObstacleBox("obs_part_2", "Partition Wall East", "concrete", (11.0, 4.4, 0.0), (11.6, 11.0, 2.35), 0.50, 0.13),
        ]


def compute_nlos_matrix(
    anchors: np.ndarray,
    targets: np.ndarray,
    obstacles: List[ObstacleBox],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Vectorized exact slab-method ray-AABB NLOS blockage matrices between every target (T)
    and anchor (M). Mathematically identical to per-segment intersection testing, ~15-30x faster.

    Returns:
        is_nlos: bool array (T, M)
        bias_matrix: float array (T, M) total additive positive NLOS ranging bias (m)
        extra_sigma_matrix: float array (T, M) extra ranging std dev (m)
    """
    anchors = np.asarray(anchors, dtype=np.float64)
    targets = np.asarray(targets, dtype=np.float64)
    T = len(targets)
    M = len(anchors)
    is_nlos = np.zeros((T, M), dtype=bool)
    bias_matrix = np.zeros((T, M), dtype=np.float64)
    extra_sigma_matrix = np.zeros((T, M), dtype=np.float64)

    if not obstacles or T == 0 or M == 0:
        return is_nlos, bias_matrix, extra_sigma_matrix

    # Ray origins p0 = anchors (1, M, 3), directions d = targets - anchors (T, M, 3)
    p0 = anchors[None, :, :]
    d = targets[:, None, :] - p0
    parallel = np.abs(d) < 1e-12
    safe_d = np.where(parallel, 1.0, d)
    inv_d = 1.0 / safe_d

    for obs in obstacles:
        bmin = np.asarray(obs.min_pt, dtype=np.float64)
        bmax = np.asarray(obs.max_pt, dtype=np.float64)

        t1 = (bmin - p0) * inv_d
        t2 = (bmax - p0) * inv_d
        t_low = np.minimum(t1, t2)
        t_high = np.maximum(t1, t2)

        # Parallel axes must already lie inside the slab
        outside_par = parallel & ((p0 < bmin) | (p0 > bmax))
        miss_par = np.any(outside_par, axis=2)

        t_low = np.where(parallel, -np.inf, t_low)
        t_high = np.where(parallel, np.inf, t_high)

        tmin = np.maximum(0.0, np.max(t_low, axis=2))
        tmax = np.minimum(1.0, np.min(t_high, axis=2))
        hit = (~miss_par) & (tmin <= tmax)

        is_nlos |= hit
        bias_matrix += hit * obs.nlos_bias_m
        extra_sigma_matrix += hit * (obs.nlos_sigma_extra_m ** 2)

    extra_sigma_matrix = np.sqrt(extra_sigma_matrix)
    return is_nlos, bias_matrix, extra_sigma_matrix


def sample_obstacle_free_targets(
    room: Room,
    obstacles: List[ObstacleBox],
    n_targets: int = 40,
    seed: int = 1234,
    margin: float = 0.35,
) -> np.ndarray:
    """Samples deterministic obstacle-free 3D target positions inside the room."""
    rng = np.random.default_rng(seed)
    pts: List[np.ndarray] = []
    attempts = 0
    while len(pts) < n_targets and attempts < n_targets * 50:
        attempts += 1
        cand = np.array([
            rng.uniform(margin, room.length - margin),
            rng.uniform(margin, room.width - margin),
            rng.uniform(0.25, room.height - 0.25),
        ], dtype=np.float64)
        if not any(obs.contains_point(cand, margin=0.15) for obs in obstacles):
            pts.append(cand)
    return np.array(pts, dtype=np.float64)


def generate_nlos_measurements(
    anchors: np.ndarray,
    target: np.ndarray,
    obstacles: List[ObstacleBox],
    noise_sigma: float = 0.05,
    rng: Optional[np.random.Generator] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generates realistic LOS + NLOS UWB ranges for a single target.
    Returns (measured_distances, is_nlos_flags).
    """
    if rng is None:
        rng = np.random.default_rng()
    anchors = np.asarray(anchors, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64).reshape(3)
    true_dists = np.linalg.norm(anchors - target, axis=1)
    is_nlos, bias_mat, extra_sig_mat = compute_nlos_matrix(anchors, target.reshape(1, 3), obstacles)
    flags = is_nlos[0]
    biases = bias_mat[0]
    sigmas = np.sqrt(noise_sigma ** 2 + extra_sig_mat[0] ** 2)
    noise = rng.normal(0.0, sigmas)
    # Positive NLOS bias shifts measured distance outward (delayed first-path arrival)
    measured = np.maximum(0.01, true_dists + biases + noise)
    return measured, flags


def anchor_mounting_penalty(anchors: np.ndarray, room: Room, wall_tolerance_m: float = 0.50) -> float:
    """
    Computes the mean excess distance (m) of anchors away from the nearest mountable
    perimeter wall (x=0, x=Lx, y=0, y=Ly). Anchors within wall_tolerance_m incur 0 penalty.
    Directly penalizes un-cableable floating mid-air anchor coordinates.
    """
    penalties = []
    for a in anchors:
        dist_wall = min(a[0], room.length - a[0], a[1], room.width - a[1])
        excess = max(0.0, float(dist_wall) - wall_tolerance_m)
        penalties.append(excess)
    return float(np.mean(penalties))


def anchor_obstacle_penalty(anchors: np.ndarray, obstacles: List[ObstacleBox], clearance_m: float = 0.15) -> float:
    """Heavy penalty if any anchor is placed inside (or touching) a physical obstacle."""
    count = 0
    for a in anchors:
        if any(obs.contains_point(a, margin=clearance_m) for obs in obstacles):
            count += 1
    return float(count)
