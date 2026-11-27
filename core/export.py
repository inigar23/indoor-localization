"""
3D Indoor Localization: Data Export and Reproducibility Engine.
Exports full experiment records, simulation configurations, and evaluation metrics to CSV and JSON.
Provides serialization and deserialization for exact scientific reproducibility.
"""

import csv
import json
import io
from typing import Dict, Any, Optional
import numpy as np


class ExperimentExporter:
    """Manages CSV and JSON serialization for research experiments."""

    @staticmethod
    def to_json(experiment_data: Dict[str, Any], indent: int = 2) -> str:
        """Serializes complete experiment state to formatted JSON string."""
        # Convert any numpy types to native Python
        def default_serializer(obj):
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            if isinstance(obj, (np.floating, np.float32, np.float64)):
                return float(obj)
            if isinstance(obj, (np.integer, np.int32, np.int64)):
                return int(obj)
            if isinstance(obj, np.bool_):
                return bool(obj)
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

        return json.dumps(experiment_data, indent=indent, default=default_serializer)

    @staticmethod
    def to_csv_samples(experiment_data: Dict[str, Any]) -> str:
        """
        Exports sample-by-sample localization results to CSV format.
        Columns: Target_ID, Region, True_X, True_Y, True_Z, Est_X, Est_Y, Est_Z,
                 Error_3D_m, Error_H_m, Error_V_m, GDOP, VDOP, Success
        """
        output = io.StringIO()
        writer = csv.writer(output)

        # Header metadata
        writer.writerow(["# 3D Indoor Localization Research Simulation Experiment Data"])
        room_info = experiment_data.get("room", {})
        writer.writerow(["# Room Preset", room_info.get("name", "Unknown")])
        writer.writerow(["# Dimensions (m)", f"{room_info.get('length_m')} x {room_info.get('width_m')} x {room_info.get('height_m')} (9 ft)"])
        writer.writerow(["# Strategy", experiment_data.get("strategy_name", "Custom")])
        writer.writerow(["# Noise Sigma (m)", experiment_data.get("noise_sigma", 0.0)])
        writer.writerow(["# Random Seed", experiment_data.get("random_seed", "None")])
        writer.writerow([])

        # Table header
        writer.writerow([
            "target_id",
            "region",
            "true_x",
            "true_y",
            "true_z",
            "est_x",
            "est_y",
            "est_z",
            "error_3d_m",
            "error_horizontal_m",
            "error_vertical_m",
            "gdop",
            "vdop",
            "success",
        ])

        samples = experiment_data.get("samples", [])
        for s in samples:
            tp = s.get("true_pos", [0, 0, 0])
            ep = s.get("estimated_pos", [0, 0, 0])
            writer.writerow([
                s.get("target_idx", 0),
                s.get("region", "interior"),
                tp[0],
                tp[1],
                tp[2],
                ep[0],
                ep[1],
                ep[2],
                s.get("error_3d", 0.0),
                s.get("error_horizontal", 0.0),
                s.get("error_vertical", 0.0),
                s.get("gdop", 999.0),
                s.get("vdop", 999.0),
                1 if s.get("success", False) else 0,
            ])

        return output.getvalue()

    @staticmethod
    def to_csv_summary(strategies_comparison: list) -> str:
        """
        Exports comparative summary of multiple strategies to CSV format.
        """
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow(["# Strategy Comparison Summary"])
        writer.writerow([
            "strategy_id",
            "strategy_name",
            "n_anchors",
            "noise_sigma_m",
            "mean_error_m",
            "median_error_m",
            "rmse_m",
            "std_error_m",
            "p90_error_m",
            "p95_error_m",
            "max_error_m",
            "mean_gdop",
            "mean_vdop",
            "failed_rate_percent",
            "mean_ci_95_low",
            "mean_ci_95_high",
            "rmse_ci_95_low",
            "rmse_ci_95_high",
        ])

        for strat in strategies_comparison:
            mean_ci = strat.get("mean_ci_95", [0, 0])
            rmse_ci = strat.get("rmse_ci_95", [0, 0])
            writer.writerow([
                strat.get("strategy_id"),
                strat.get("strategy_name"),
                strat.get("n_anchors"),
                strat.get("noise_sigma"),
                strat.get("mean_error"),
                strat.get("median_error"),
                strat.get("rmse"),
                strat.get("std_error"),
                strat.get("p90_error"),
                strat.get("p95_error"),
                strat.get("max_error"),
                strat.get("mean_gdop"),
                strat.get("mean_vdop"),
                strat.get("failed_rate_percent"),
                mean_ci[0],
                mean_ci[1],
                rmse_ci[0],
                rmse_ci[1],
            ])

        return output.getvalue()
