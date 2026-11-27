"""
3D Indoor Localization Simulation: Anchor Placement Strategies and Distance Measurement Models.
Implements standard baselines, vertically distributed, interior, random, deliberately degenerate
arrangements, and realistic Gaussian distance noise.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from core.geometry import Room


class AnchorStrategy:
    """Metadata and explanation for an anchor placement strategy."""

    def __init__(
        self,
        strategy_id: str,
        name: str,
        description: str,
        rationale: str,
        expected_horizontal_performance: str,
        expected_vertical_performance: str,
        is_anti_pattern: bool = False,
    ):
        self.strategy_id = strategy_id
        self.name = name
        self.description = description
        self.rationale = rationale
        self.expected_horizontal_performance = expected_horizontal_performance
        self.expected_vertical_performance = expected_vertical_performance
        self.is_anti_pattern = is_anti_pattern

    def to_dict(self) -> dict:
        return {
            "strategy_id": self.strategy_id,
            "name": self.name,
            "description": self.description,
            "rationale": self.rationale,
            "expected_horizontal_performance": self.expected_horizontal_performance,
            "expected_vertical_performance": self.expected_vertical_performance,
            "is_anti_pattern": self.is_anti_pattern,
        }


STRATEGY_REGISTRY: Dict[str, AnchorStrategy] = {
    "corner_based": AnchorStrategy(
        strategy_id="corner_based",
        name="Corner-Based Placement",
        description="Anchors positioned at or near the 3D corners of the room volume.",
        rationale=(
            "Maximizes the convex hull area and spatial baseline in horizontal dimensions. "
            "When anchor count is >= 8, all 8 vertices of the cuboid are occupied, providing both "
            "maximum horizontal span and full ceiling-to-floor vertical separation."
        ),
        expected_horizontal_performance="Excellent: wide angular aperture across the horizontal room footprint.",
        expected_vertical_performance="Good if both high and low corners are utilized; mediocre if only ceiling corners are used.",
        is_anti_pattern=False,
    ),
    "wall_based": AnchorStrategy(
        strategy_id="wall_based",
        name="Wall-Based Placement",
        description="Anchors distributed along perimeter walls at staggered heights.",
        rationale=(
            "Standard practical installation convention where infrastructure is mounted to architectural walls. "
            "Anchors are staggered at alternating elevations (e.g. 0.5 m, 1.6 m, 2.6 m) along the perimeter "
            "to introduce vertical diversity while maintaining clear lines of sight across the interior."
        ),
        expected_horizontal_performance="Very good: provides strong perimeter coverage surrounding interior targets.",
        expected_vertical_performance="Moderate to Good: staggered wall heights supply essential vertical diversity.",
        is_anti_pattern=False,
    ),
    "vertically_distributed": AnchorStrategy(
        strategy_id="vertically_distributed",
        name="Vertically Distributed Placement",
        description="Anchors explicitly arranged with maximized vertical aperture (low, mid, and high elevations).",
        rationale=(
            "Specifically engineered to overcome the classic 3D indoor localization bottleneck: vertical dilution of precision (VDOP). "
            "Since indoor ceiling heights are constrained (9 ft = 2.7432 m), horizontal dimensions typically dwarf vertical dimensions. "
            "Placing half the anchors low (0.2 m - 0.5 m) and half high (2.2 m - 2.6 m) guarantees non-zero vertical line-of-sight components."
        ),
        expected_horizontal_performance="High: distributed across room quadrants.",
        expected_vertical_performance="Superior: maximizes vertical geometric diversity, minimizing VDOP.",
        is_anti_pattern=False,
    ),
    "interior": AnchorStrategy(
        strategy_id="interior",
        name="Interior Placement",
        description="Anchors positioned inside the room volume away from perimeter walls.",
        rationale=(
            "Represents setups where anchors are suspended from trusses, placed on interior pillars, or mounted on stands. "
            "Reduces distance extremes between anchors and interior targets, but may sacrifice coverage for targets near outer walls."
        ),
        expected_horizontal_performance="Good in central core; degraded near outer perimeter walls and corners.",
        expected_vertical_performance="Moderate: depends on vertical staggering.",
        is_anti_pattern=False,
    ),
    "random": AnchorStrategy(
        strategy_id="random",
        name="Random Placement",
        description="Anchors placed with independent uniform random coordinates throughout the 3D volume.",
        rationale=(
            "Serves as an unbiased empirical baseline. Highlights what happens when nodes are deployed opportunistically "
            "without geometric planning. Often exhibits spatial clustering or near-coplanarity by chance."
        ),
        expected_horizontal_performance="Variable: occasionally decent, frequently sub-optimal due to clustering.",
        expected_vertical_performance="Variable: high risk of poor vertical conditioning if randomly clustered in height.",
        is_anti_pattern=False,
    ),
    "deliberate_coplanar": AnchorStrategy(
        strategy_id="deliberate_coplanar",
        name="Deliberately Poor: Coplanar Ceiling Anchors",
        description="All anchors mounted at identical ceiling height (z = 2.70 m). Common real-world deployment mistake.",
        rationale=(
            "Critical research baseline: Demonstrates the mathematical singularity of coplanar anchors in 3D multilateration. "
            "Because all anchors share the same Z-coordinate, the Jacobian column for Z has identical sign for all interior targets. "
            "This results in a near-singular Fisher Information Matrix, infinite/explosive VDOP, and reflection ambiguity."
        ),
        expected_horizontal_performance="Acceptable horizontal (X-Y) conditioning.",
        expected_vertical_performance="Catastrophic: VDOP explodes, Z-error becomes enormous under noise.",
        is_anti_pattern=True,
    ),
    "deliberate_collinear": AnchorStrategy(
        strategy_id="deliberate_collinear",
        name="Deliberately Poor: Collinear Anchors",
        description="All anchors aligned along a single line (e.g. along one wall or ceiling rail).",
        rationale=(
            "Demonstrates rank-deficiency. Localization perpendicular to the line is mathematically impossible or ill-conditioned, "
            "producing rotational ambiguity around the axis of anchors."
        ),
        expected_horizontal_performance="Catastrophic: rank-deficient geometry.",
        expected_vertical_performance="Catastrophic.",
        is_anti_pattern=True,
    ),
    "deliberate_clustered": AnchorStrategy(
        strategy_id="deliberate_clustered",
        name="Deliberately Poor: Clustered in Corner",
        description="All anchors crammed into a tight 1 m³ zone in one corner.",
        rationale=(
            "Demonstrates poor geometric dilution of precision (GDOP) across the room. Small baseline between anchors "
            "acts like a point source at long range, amplifying ranging noise into massive positional errors across the room."
        ),
        expected_horizontal_performance="Extremely poor across distant room regions.",
        expected_vertical_performance="Extremely poor.",
        is_anti_pattern=True,
    ),
    "optimized": AnchorStrategy(
        strategy_id="optimized",
        name="Optimization-Based Placement",
        description="Anchor coordinates searched via mathematical optimization (Differential Evolution / PSO).",
        rationale=(
            "Optimizes an objective function (e.g. mean GDOP or RMSE over a training grid of target points) subject to "
            "room boundary constraints [0, Lx] × [0, Ly] × [0, Lz]. Finds geometric tradeoffs that balance coverage, "
            "aperture, and vertical diversity. Must be tested against independent validation targets."
        ),
        expected_horizontal_performance="Optimized for balanced coverage across the entire room volume.",
        expected_vertical_performance="Engineered to balance horizontal and vertical dilution of precision.",
        is_anti_pattern=False,
    ),
}


class AnchorPlacementGenerator:
    """Generates anchor coordinates for a room under various strategies and anchor counts."""

    @staticmethod
    def generate(room: Room, strategy_id: str, n_anchors: int = 4, seed: Optional[int] = 42) -> np.ndarray:
        """
        Generates 3D coordinates for N anchors within the specified room.
        Returns np.ndarray of shape (n_anchors, 3).
        """
        n_anchors = max(4, int(n_anchors))
        Lx, Ly, Lz = room.length, room.width, room.height
        margin_xy = 0.3
        z_low = 0.35
        z_high = Lz - 0.15

        if strategy_id == "corner_based":
            # 8 primary cuboid corners
            all_corners = np.array([
                [margin_xy, margin_xy, z_low],                       # 0: bottom SW
                [Lx - margin_xy, margin_xy, z_high],                 # 1: top SE
                [margin_xy, Ly - margin_xy, z_high],                 # 2: top NW
                [Lx - margin_xy, Ly - margin_xy, z_low],             # 3: bottom NE
                [margin_xy, margin_xy, z_high],                      # 4: top SW
                [Lx - margin_xy, margin_xy, z_low],                  # 5: bottom SE
                [margin_xy, Ly - margin_xy, z_low],                  # 6: bottom NW
                [Lx - margin_xy, Ly - margin_xy, z_high],            # 7: top NE
            ], dtype=np.float64)

            if n_anchors <= 8:
                anchors = all_corners[:n_anchors].copy()
            else:
                # Add midpoints along walls at staggered heights
                anchors = list(all_corners)
                wall_mids = [
                    [Lx / 2, margin_xy, (z_low + z_high) / 2],
                    [Lx / 2, Ly - margin_xy, z_high],
                    [margin_xy, Ly / 2, z_low],
                    [Lx - margin_xy, Ly / 2, z_high],
                ]
                for i in range(n_anchors - 8):
                    anchors.append(wall_mids[i % len(wall_mids)])
                anchors = np.array(anchors[:n_anchors], dtype=np.float64)
            return anchors

        elif strategy_id == "wall_based":
            # Distribute around the perimeter at staggered heights
            perimeter = 2 * (Lx + Ly)
            t_vals = np.linspace(0, perimeter, n_anchors, endpoint=False)
            anchors = []
            heights = [z_low, (z_low + z_high) / 2, z_high]

            for i, t in enumerate(t_vals):
                z = heights[i % len(heights)]
                if t < Lx:  # South wall (y ~ margin)
                    x = margin_xy + (t / Lx) * (Lx - 2 * margin_xy)
                    y = margin_xy
                elif t < Lx + Ly:  # East wall (x ~ Lx - margin)
                    x = Lx - margin_xy
                    y = margin_xy + ((t - Lx) / Ly) * (Ly - 2 * margin_xy)
                elif t < 2 * Lx + Ly:  # North wall (y ~ Ly - margin)
                    x = Lx - margin_xy - ((t - Lx - Ly) / Lx) * (Lx - 2 * margin_xy)
                    y = Ly - margin_xy
                else:  # West wall (x ~ margin)
                    x = margin_xy
                    y = Ly - margin_xy - ((t - 2 * Lx - Ly) / Ly) * (Ly - 2 * margin_xy)
                anchors.append([x, y, z])
            return np.array(anchors, dtype=np.float64)

        elif strategy_id == "vertically_distributed":
            # Explicit high/low pairing with maximum spatial spread
            anchors = []
            # Divide perimeter or grid into n_anchors points
            # Alternating between z_low (0.3m) and z_high (2.6m) and mid (1.4m)
            angles = np.linspace(0, 2 * np.pi, n_anchors, endpoint=False)
            cx, cy = Lx / 2, Ly / 2
            rx, ry = (Lx / 2) - margin_xy, (Ly / 2) - margin_xy

            z_ladder = np.linspace(z_low, z_high, n_anchors)
            # Shuffle z_ladder so opposite nodes have high/low contrast
            perm = []
            left, right = 0, n_anchors - 1
            while left <= right:
                if left == right:
                    perm.append(left)
                else:
                    perm.append(left)
                    perm.append(right)
                left += 1
                right -= 1
            z_pattern = z_ladder[perm]

            for i, ang in enumerate(angles):
                x = cx + rx * np.cos(ang)
                y = cy + ry * np.sin(ang)
                z = z_pattern[i]
                anchors.append([x, y, z])
            return np.array(anchors, dtype=np.float64)

        elif strategy_id == "interior":
            # Placed inside the room, offset from walls
            anchors = []
            offset_x = 0.25 * Lx
            offset_y = 0.25 * Ly
            angles = np.linspace(0, 2 * np.pi, n_anchors, endpoint=False)
            cx, cy = Lx / 2, Ly / 2
            rx, ry = (Lx / 2) - offset_x, (Ly / 2) - offset_y
            heights = [z_low + 0.2, (z_low + z_high) / 2, z_high - 0.2]

            for i, ang in enumerate(angles):
                x = cx + rx * np.cos(ang)
                y = cy + ry * np.sin(ang)
                z = heights[i % len(heights)]
                anchors.append([x, y, z])
            return np.array(anchors, dtype=np.float64)

        elif strategy_id == "random":
            rng = np.random.default_rng(seed)
            x = rng.uniform(margin_xy, Lx - margin_xy, size=n_anchors)
            y = rng.uniform(margin_xy, Ly - margin_xy, size=n_anchors)
            z = rng.uniform(z_low, z_high, size=n_anchors)
            return np.column_stack([x, y, z])

        elif strategy_id == "deliberate_coplanar":
            # All anchors at exact ceiling height (z = Lz - 0.05m)
            ceiling_z = Lz - 0.05
            angles = np.linspace(0, 2 * np.pi, n_anchors, endpoint=False)
            cx, cy = Lx / 2, Ly / 2
            rx, ry = (Lx / 2) - margin_xy, (Ly / 2) - margin_xy
            anchors = []
            for ang in angles:
                x = cx + rx * np.cos(ang)
                y = cy + ry * np.sin(ang)
                anchors.append([x, y, ceiling_z])
            return np.array(anchors, dtype=np.float64)

        elif strategy_id == "deliberate_collinear":
            # All anchors along a line at x = Lx/2, y = Ly/2, varying z or x
            x = np.linspace(1.0, Lx - 1.0, n_anchors)
            y = np.full(n_anchors, Ly / 2)
            z = np.full(n_anchors, (z_low + z_high) / 2)
            return np.column_stack([x, y, z])

        elif strategy_id == "deliberate_clustered":
            # Crammed into a 0.8m x 0.8m x 0.8m box in corner (0,0)
            rng = np.random.default_rng(seed if seed is not None else 123)
            x = rng.uniform(0.2, 1.0, size=n_anchors)
            y = rng.uniform(0.2, 1.0, size=n_anchors)
            z = rng.uniform(0.2, 1.0, size=n_anchors)
            return np.column_stack([x, y, z])

        else:
            # Fallback to corner-based
            return AnchorPlacementGenerator.generate(room, "corner_based", n_anchors, seed)


def generate_measurements(
    target: np.ndarray,
    anchors: np.ndarray,
    noise_sigma: float = 0.0,
    seed: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Simulates distance measurements between 3D target and M anchors.

    d_i^* = ||target - anchor_i||_2 (True Euclidean distance)
    d_i = max(0.01, d_i^* + e_i), where e_i ~ N(0, noise_sigma^2)

    Returns:
    - measured_distances: shape (M,)
    - true_distances: shape (M,)
    - noise_errors: shape (M,)
    """
    target = np.asarray(target, dtype=np.float64).reshape(3)
    anchors = np.asarray(anchors, dtype=np.float64)

    # True 3D Euclidean distances
    diffs = anchors - target  # shape (M, 3)
    true_distances = np.linalg.norm(diffs, axis=1)

    if noise_sigma <= 1e-9:
        noise = np.zeros_like(true_distances)
        measured = true_distances.copy()
    else:
        rng = np.random.default_rng(seed)
        noise = rng.normal(loc=0.0, scale=noise_sigma, size=len(true_distances))
        measured = np.maximum(0.01, true_distances + noise)

    return measured, true_distances, noise
