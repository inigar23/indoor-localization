"""
3D Indoor Localization Research Simulation: Room Geometry and Coordinate Systems.
Defines room presets, boundary constraints, and spatial target sampling.
Room height is fixed at 9 feet = 2.7432 metres across all rooms.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np

# Standard constant: 9 feet in metres (1 foot = 0.3048 m)
FIXED_ROOM_HEIGHT_METERS: float = 2.7432
FIXED_ROOM_HEIGHT_FEET: float = 9.0


@dataclass(frozen=True)
class RoomPreset:
    id: str
    name: str
    length: float  # X dimension (m)
    width: float   # Y dimension (m)
    height: float = FIXED_ROOM_HEIGHT_METERS  # Z dimension (m)
    height_feet: float = FIXED_ROOM_HEIGHT_FEET
    description: str = ""


# Defined room presets as required by research specifications
ROOM_PRESETS: Dict[str, RoomPreset] = {
    "room_a": RoomPreset(
        id="room_a",
        name="Room A (Square Office/Lab)",
        length=10.0,
        width=10.0,
        height=FIXED_ROOM_HEIGHT_METERS,
        description="10 m × 10 m × 9 ft (2.7432 m). Balanced square aspect ratio.",
    ),
    "room_b": RoomPreset(
        id="room_b",
        name="Room B (Rectangular Hall)",
        length=16.0,
        width=11.0,
        height=FIXED_ROOM_HEIGHT_METERS,
        description="16 m × 11 m × 9 ft (2.7432 m). Medium-large rectangular geometry.",
    ),
    "room_c": RoomPreset(
        id="room_c",
        name="Room C (Elongated Warehouse/Corridor Hall)",
        length=17.0,
        width=11.0,
        height=FIXED_ROOM_HEIGHT_METERS,
        description="17 m × 11 m × 9 ft (2.7432 m). High aspect-ratio commercial space.",
    ),
}


class Room:
    """
    Encapsulates 3D room boundaries and spatial operations.
    All internal calculations use metres.
    """

    def __init__(self, preset_id: str = "room_a", custom_length: Optional[float] = None, custom_width: Optional[float] = None):
        if preset_id in ROOM_PRESETS:
            preset = ROOM_PRESETS[preset_id]
            self.preset_id = preset.id
            self.name = preset.name
            self.length = preset.length
            self.width = preset.width
            self.height = FIXED_ROOM_HEIGHT_METERS
            self.description = preset.description
        else:
            self.preset_id = "custom"
            self.name = "Custom Room"
            self.length = float(custom_length if custom_length is not None else 10.0)
            self.width = float(custom_width if custom_width is not None else 10.0)
            self.height = FIXED_ROOM_HEIGHT_METERS
            self.description = f"{self.length} m × {self.width} m × 9 ft (2.7432 m)"

    @property
    def bounds(self) -> Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]]:
        """Returns ((0, Lx), (0, Ly), (0, Lz))."""
        return ((0.0, self.length), (0.0, self.width), (0.0, self.height))

    @property
    def bounds_array(self) -> np.ndarray:
        """Returns [[0, Lx], [0, Ly], [0, Lz]]."""
        return np.array([[0.0, self.length], [0.0, self.width], [0.0, self.height]], dtype=np.float64)

    @property
    def volume(self) -> float:
        """Volume in cubic metres."""
        return self.length * self.width * self.height

    @property
    def floor_area(self) -> float:
        """Floor area in square metres."""
        return self.length * self.width

    def contains(self, point: np.ndarray, margin: float = 0.0) -> bool:
        """Checks if a point (x, y, z) is inside the room with an optional margin."""
        p = np.asarray(point, dtype=np.float64)
        return (
            -margin <= p[0] <= self.length + margin
            and -margin <= p[1] <= self.width + margin
            and -margin <= p[2] <= self.height + margin
        )

    def clamp(self, point: np.ndarray, margin: float = 0.0) -> np.ndarray:
        """Clamps a 3D point strictly inside room boundaries."""
        p = np.asarray(point, dtype=np.float64).copy()
        p[0] = np.clip(p[0], margin, self.length - margin)
        p[1] = np.clip(p[1], margin, self.width - margin)
        p[2] = np.clip(p[2], margin, self.height - margin)
        return p

    def sample_uniform_targets(self, n_samples: int, seed: Optional[int] = None, margin: float = 0.1) -> np.ndarray:
        """
        Samples uniformly distributed 3D target coordinates across the room volume.
        Returns array of shape (n_samples, 3).
        """
        rng = np.random.default_rng(seed)
        x = rng.uniform(margin, self.length - margin, size=n_samples)
        y = rng.uniform(margin, self.width - margin, size=n_samples)
        z = rng.uniform(margin, self.height - margin, size=n_samples)
        return np.column_stack([x, y, z])

    def sample_grid_targets(self, nx: int = 5, ny: int = 5, nz: int = 3, margin: float = 0.2) -> np.ndarray:
        """
        Generates a regular 3D lattice grid of target evaluation points.
        Returns array of shape (nx * ny * nz, 3).
        """
        xs = np.linspace(margin, self.length - margin, nx)
        ys = np.linspace(margin, self.width - margin, ny)
        zs = np.linspace(margin, self.height - margin, nz)
        gx, gy, gz = np.meshgrid(xs, ys, zs, indexing="ij")
        return np.column_stack([gx.ravel(), gy.ravel(), gz.ravel()])

    def classify_target_region(
        self,
        point: np.ndarray,
        wall_margin: float = 0.8,
        corner_margin: float = 1.2,
        z_margin: float = 0.35,
    ) -> str:
        """
        Classifies a 3D target position into a room zone:
        - 'corner': near one of the 8 room vertices
        - 'floor': near the ground plane (z <= z_margin)
        - 'ceiling': near the ceiling plane (z >= height - z_margin)
        - 'wall': near a perimeter wall (x or y within wall_margin)
        - 'interior': inside central open space
        """
        p = np.asarray(point, dtype=np.float64)
        x, y, z = p[0], p[1], p[2]

        near_x_wall = (x <= wall_margin) or (x >= self.length - wall_margin)
        near_y_wall = (y <= wall_margin) or (y >= self.width - wall_margin)
        near_corner_xy = (x <= corner_margin or x >= self.length - corner_margin) and (
            y <= corner_margin or y >= self.width - corner_margin
        )

        near_floor = z <= z_margin
        near_ceiling = z >= self.height - z_margin

        if near_corner_xy and (near_floor or near_ceiling):
            return "corner"
        if near_floor:
            return "floor"
        if near_ceiling:
            return "ceiling"
        if near_x_wall or near_y_wall:
            return "wall"
        return "interior"

    def sample_stratified_targets(
        self,
        n_interior: int = 20,
        n_wall: int = 15,
        n_corner: int = 10,
        n_floor: int = 10,
        n_ceiling: int = 10,
        seed: Optional[int] = None,
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Generates stratified target positions to evaluate edge cases:
        targets near walls, corners, floor, ceiling, and interior.
        """
        rng = np.random.default_rng(seed)
        points = []
        labels = []

        # 1. Interior: strictly buffered away from walls and floor/ceiling
        wall_buff_x = 0.2 * self.length
        wall_buff_y = 0.2 * self.width
        z_buff = 0.25 * self.height
        for _ in range(n_interior):
            pt = np.array([
                rng.uniform(wall_buff_x, self.length - wall_buff_x),
                rng.uniform(wall_buff_y, self.width - wall_buff_y),
                rng.uniform(z_buff, self.height - z_buff),
            ])
            points.append(pt)
            labels.append("interior")

        # 2. Near Walls: within 0.3m of X or Y walls, mid-height
        for _ in range(n_wall):
            wall_choice = rng.integers(0, 4)
            if wall_choice == 0:  # x ~ 0
                pt = np.array([rng.uniform(0.05, 0.35), rng.uniform(0.5, self.width - 0.5), rng.uniform(0.4, self.height - 0.4)])
            elif wall_choice == 1:  # x ~ Lx
                pt = np.array([self.length - rng.uniform(0.05, 0.35), rng.uniform(0.5, self.width - 0.5), rng.uniform(0.4, self.height - 0.4)])
            elif wall_choice == 2:  # y ~ 0
                pt = np.array([rng.uniform(0.5, self.length - 0.5), rng.uniform(0.05, 0.35), rng.uniform(0.4, self.height - 0.4)])
            else:  # y ~ Ly
                pt = np.array([rng.uniform(0.5, self.length - 0.5), self.width - rng.uniform(0.05, 0.35), rng.uniform(0.4, self.height - 0.4)])
            points.append(pt)
            labels.append("wall")

        # 3. Near Corners: close to 4 vertical edges
        corners_xy = [
            (0.3, 0.3),
            (self.length - 0.3, 0.3),
            (0.3, self.width - 0.3),
            (self.length - 0.3, self.width - 0.3),
        ]
        for _ in range(n_corner):
            c_xy = corners_xy[rng.integers(0, len(corners_xy))]
            pt = np.array([
                np.clip(c_xy[0] + rng.normal(0, 0.15), 0.05, self.length - 0.05),
                np.clip(c_xy[1] + rng.normal(0, 0.15), 0.05, self.width - 0.05),
                rng.uniform(0.2, self.height - 0.2),
            ])
            points.append(pt)
            labels.append("corner")

        # 4. Near Floor: z in [0.05, 0.25]
        for _ in range(n_floor):
            pt = np.array([
                rng.uniform(0.5, self.length - 0.5),
                rng.uniform(0.5, self.width - 0.5),
                rng.uniform(0.05, 0.25),
            ])
            points.append(pt)
            labels.append("floor")

        # 5. Near Ceiling: z in [height - 0.25, height - 0.05]
        for _ in range(n_ceiling):
            pt = np.array([
                rng.uniform(0.5, self.length - 0.5),
                rng.uniform(0.5, self.width - 0.5),
                rng.uniform(self.height - 0.25, self.height - 0.05),
            ])
            points.append(pt)
            labels.append("ceiling")

        return np.array(points, dtype=np.float64), labels

    def to_dict(self) -> dict:
        return {
            "preset_id": self.preset_id,
            "name": self.name,
            "length_m": round(self.length, 4),
            "width_m": round(self.width, 4),
            "height_m": round(self.height, 4),
            "height_ft": FIXED_ROOM_HEIGHT_FEET,
            "volume_m3": round(self.volume, 4),
            "floor_area_m2": round(self.floor_area, 4),
            "description": self.description,
        }
