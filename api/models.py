"""
Pydantic schema models for the 3D Indoor Localization Simulation API.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RoomConfigRequest(BaseModel):
    preset_id: str = Field("room_a", description="Room preset: room_a, room_b, room_c, or custom")
    custom_length: Optional[float] = Field(None, description="Custom length in metres if preset_id is custom")
    custom_width: Optional[float] = Field(None, description="Custom width in metres if preset_id is custom")


class SingleSimulateRequest(BaseModel):
    room_id: str = "room_a"
    anchors: List[List[float]]
    target: List[float]
    noise_sigma: float = 0.05
    seed: Optional[int] = 42


class ExperimentRequest(BaseModel):
    room_id: str = "room_a"
    strategy_id: Optional[str] = "custom"
    anchors: List[List[float]]
    n_targets: int = 50
    target_sampling: str = "stratified"  # 'uniform', 'stratified', 'grid'
    noise_sigma: float = 0.05
    seed: Optional[int] = 42


class CompareStrategiesRequest(BaseModel):
    room_id: str = "room_a"
    n_anchors: int = 6
    noise_sigma: float = 0.05
    n_targets: int = 60
    seed: Optional[int] = 42
    include_anti_patterns: bool = True
    include_optimization: bool = True


class OptimizeRequest(BaseModel):
    room_id: str = "room_a"
    n_anchors: int = 4
    algorithm: str = "differential_evolution"  # 'differential_evolution' or 'pso'
    max_iter: int = 30
    seed: Optional[int] = 42


class AblationRequest(BaseModel):
    room_id: str = "room_a"
    anchors: List[List[float]]
    noise_sigma: float = 0.05
    seed: Optional[int] = 42


class SensitivityRequest(BaseModel):
    room_id: str = "room_a"
    anchors: List[List[float]]
    delta_perturb: float = 0.10
    noise_sigma: float = 0.05
    seed: Optional[int] = 42


class ExportRequest(BaseModel):
    format: str = "json"  # 'json', 'csv_samples', 'csv_summary'
    experiment_data: Dict[str, Any]
