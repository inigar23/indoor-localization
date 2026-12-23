"""
FastAPI Server for 3D Indoor Localization Research Simulation.
Provides endpoints for simulation, optimization, comparative analysis,
ablation, coordinate sensitivity, and data export. Serves the interactive 3D Web Dashboard.
"""

import os
from typing import Dict, List, Any
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from core.geometry import Room, ROOM_PRESETS, FIXED_ROOM_HEIGHT_METERS, FIXED_ROOM_HEIGHT_FEET
from core.simulation import (
    AnchorPlacementGenerator,
    STRATEGY_REGISTRY,
    generate_measurements,
)
from core.estimator import Multilateration3DEstimator
from core.optimizer import AnchorOptimizer
from core.analysis import (
    evaluate_configuration,
    paired_strategy_comparison,
    run_ablation_study,
    run_coordinate_sensitivity_study,
)
from core.export import ExperimentExporter
from api.models import (
    SingleSimulateRequest,
    ExperimentRequest,
    CompareStrategiesRequest,
    OptimizeRequest,
    AblationRequest,
    SensitivityRequest,
    ExportRequest,
)

app = FastAPI(
    title="3D Indoor Localization Simulation API",
    description="Research-grade simulation platform for 3D indoor positioning and anchor-node optimization.",
    version="1.0.0",
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/presets")
def get_presets():
    """Returns available room presets, strategy metadata, and physical constants."""
    presets_data = {}
    for pid, preset in ROOM_PRESETS.items():
        presets_data[pid] = {
            "id": preset.id,
            "name": preset.name,
            "length_m": preset.length,
            "width_m": preset.width,
            "height_m": preset.height,
            "height_ft": preset.height_feet,
            "description": preset.description,
        }

    strategies_data = {}
    for sid, strat in STRATEGY_REGISTRY.items():
        strategies_data[sid] = strat.to_dict()

    return {
        "fixed_height_meters": FIXED_ROOM_HEIGHT_METERS,
        "fixed_height_feet": FIXED_ROOM_HEIGHT_FEET,
        "rooms": presets_data,
        "strategies": strategies_data,
        "anchor_counts_recommended": [4, 5, 6, 8],
    }


@app.get("/api/anchors_default")
def get_default_anchors(room_id: str = "room_a", strategy_id: str = "corner_based", n_anchors: int = 4):
    """Generates default anchor positions for a selected room and strategy."""
    room = Room(room_id)
    anchors = AnchorPlacementGenerator.generate(room, strategy_id, n_anchors)
    return {
        "room_id": room_id,
        "strategy_id": strategy_id,
        "n_anchors": len(anchors),
        "anchors": [[round(float(v), 4) for v in a] for a in anchors],
    }


@app.post("/api/simulate_single")
def simulate_single(req: SingleSimulateRequest):
    """Simulates localization of a single 3D target point."""
    room = Room(req.room_id)
    target = np.array(req.target, dtype=np.float64)

    if not req.anchors or len(req.anchors) < 4:
        dummy_pos = np.array([room.length / 2, room.width / 2, room.height / 2])
        return {
            "room": room.to_dict(),
            "estimation": {
                "estimated_pos": [round(float(v), 4) for v in dummy_pos],
                "true_pos": [round(float(v), 4) for v in target],
                "error_vector": [0.0, 0.0, 0.0],
                "error_3d": 0.0,
                "error_horizontal": 0.0,
                "error_vertical": 0.0,
                "gdop": 999.0,
                "hdop": 999.0,
                "vdop": 999.0,
                "condition_number": 1e9,
                "success": False,
                "failure_reason": "Requires at least 4 non-coplanar anchors",
                "n_iterations": 0,
            },
            "distances": {"true": [], "measured": [], "noise": []},
        }

    anchors = np.array(req.anchors, dtype=np.float64)

    measured, true_d, noise = generate_measurements(
        target=target,
        anchors=anchors,
        noise_sigma=req.noise_sigma,
        seed=req.seed,
    )

    estimator = Multilateration3DEstimator(room)
    result = estimator.estimate(
        anchors=anchors,
        measured_distances=measured,
        true_pos=target,
    )

    return {
        "room": room.to_dict(),
        "estimation": result.to_dict(),
        "distances": {
            "true": [round(float(d), 4) for d in true_d],
            "measured": [round(float(d), 4) for d in measured],
            "noise": [round(float(n), 4) for n in noise],
        },
    }


@app.post("/api/experiment")
def run_experiment(req: ExperimentRequest):
    """Runs a batch evaluation of an anchor placement across multiple 3D targets in the room."""
    room = Room(req.room_id)
    anchors = np.array(req.anchors, dtype=np.float64)

    # Sample targets based on requested distribution
    if req.target_sampling == "stratified":
        # Proportional distribution across strata
        n = max(20, req.n_targets)
        n_int = int(0.35 * n)
        n_wall = int(0.25 * n)
        n_corn = int(0.15 * n)
        n_fl = int(0.15 * n)
        n_ceil = n - (n_int + n_wall + n_corn + n_fl)
        test_targets, _ = room.sample_stratified_targets(
            n_interior=n_int,
            n_wall=n_wall,
            n_corner=n_corn,
            n_floor=n_fl,
            n_ceiling=n_ceil,
            seed=req.seed,
        )
    elif req.target_sampling == "grid":
        test_targets = room.sample_grid_targets(nx=5, ny=5, nz=3)
    else:  # uniform
        test_targets = room.sample_uniform_targets(n_samples=req.n_targets, seed=req.seed)

    eval_result = evaluate_configuration(
        room=room,
        anchors=anchors,
        test_targets=test_targets,
        noise_sigma=req.noise_sigma,
        seed=req.seed,
    )

    eval_result["room"] = room.to_dict()
    eval_result["strategy_id"] = req.strategy_id
    eval_result["anchors"] = [[round(float(v), 4) for v in a] for a in anchors]

    return eval_result


@app.post("/api/compare_strategies")
def compare_strategies(req: CompareStrategiesRequest):
    """
    Performs a fair, head-to-head comparison of all anchor placement strategies
    using identical validation targets, noise, and random seed.
    """
    room = Room(req.room_id)
    n_anchors = max(4, req.n_anchors)

    # Generate identical independent validation targets
    val_targets, _ = room.sample_stratified_targets(
        n_interior=int(0.3 * req.n_targets),
        n_wall=int(0.25 * req.n_targets),
        n_corner=int(0.15 * req.n_targets),
        n_floor=int(0.15 * req.n_targets),
        n_ceiling=int(0.15 * req.n_targets),
        seed=req.seed,
    )

    strategies_to_test = [
        "corner_based",
        "wall_based",
        "vertically_distributed",
        "interior",
        "random",
    ]

    if req.include_anti_patterns:
        strategies_to_test.extend(["deliberate_coplanar", "deliberate_collinear", "deliberate_clustered"])

    results = []
    error_arrays = {}

    for strat_id in strategies_to_test:
        anchors = AnchorPlacementGenerator.generate(room, strat_id, n_anchors, seed=req.seed)
        res = evaluate_configuration(
            room=room,
            anchors=anchors,
            test_targets=val_targets,
            noise_sigma=req.noise_sigma,
            seed=req.seed,
        )
        meta = STRATEGY_REGISTRY.get(strat_id)
        res["strategy_id"] = strat_id
        res["strategy_name"] = meta.name if meta else strat_id
        res["description"] = meta.description if meta else ""
        res["rationale"] = meta.rationale if meta else ""
        res["is_anti_pattern"] = meta.is_anti_pattern if meta else False
        res["anchors"] = [[round(float(v), 4) for v in a] for a in anchors]

        errs = np.array([s["error_3d"] for s in res["samples"]], dtype=np.float64)
        error_arrays[strat_id] = errs
        # Remove bulky per-sample data from list to keep comparison payload efficient
        del res["samples"]
        results.append(res)

    # Run optimization-based strategy if requested
    if req.include_optimization:
        optimizer = AnchorOptimizer(room, n_anchors)
        # Use separate training targets for optimization to strictly prevent overfitting
        training_targets = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.3)
        opt_anchors, opt_score, opt_meta = optimizer.optimize_differential_evolution(
            training_targets=training_targets,
            max_iter=30,
            pop_size=10,
            seed=req.seed,
        )

        # Evaluate optimized anchors on the independent validation targets
        opt_res = evaluate_configuration(
            room=room,
            anchors=opt_anchors,
            test_targets=val_targets,
            noise_sigma=req.noise_sigma,
            seed=req.seed,
        )
        opt_meta_reg = STRATEGY_REGISTRY.get("optimized")
        opt_res["strategy_id"] = "optimized"
        opt_res["strategy_name"] = "Optimization-Based Placement (DE)"
        opt_res["description"] = opt_meta_reg.description
        opt_res["rationale"] = opt_meta_reg.rationale
        opt_res["is_anti_pattern"] = False
        opt_res["anchors"] = [[round(float(v), 4) for v in a] for a in opt_anchors]
        opt_res["optimization_details"] = opt_meta

        errs_opt = np.array([s["error_3d"] for s in opt_res["samples"]], dtype=np.float64)
        error_arrays["optimized"] = errs_opt
        del opt_res["samples"]
        results.append(opt_res)

    # Find the top-performing baseline (excluding anti-patterns) by RMSE
    non_anti = [r for r in results if not r.get("is_anti_pattern", False) and r.get("strategy_id") != "optimized"]
    non_anti.sort(key=lambda x: x["rmse"])
    top_baseline_id = non_anti[0]["strategy_id"] if non_anti else "corner_based"
    top_baseline_name = non_anti[0]["strategy_name"] if non_anti else "Corner-Based"

    # Paired statistical comparisons against top baseline
    paired_tests = []
    base_errs = error_arrays[top_baseline_id]
    for r in results:
        strat_id = r["strategy_id"]
        if strat_id != top_baseline_id and strat_id in error_arrays:
            pt = paired_strategy_comparison(
                errors_baseline=base_errs,
                errors_candidate=error_arrays[strat_id],
                baseline_name=top_baseline_name,
                candidate_name=r["strategy_name"],
            )
            paired_tests.append(pt)

    return {
        "room": room.to_dict(),
        "n_anchors": n_anchors,
        "noise_sigma": req.noise_sigma,
        "n_targets": len(val_targets),
        "results": results,
        "top_baseline_strategy": top_baseline_name,
        "paired_statistical_tests": paired_tests,
    }


@app.post("/api/optimize")
def optimize_placement(req: OptimizeRequest):
    """Searches for optimal anchor coordinates using Differential Evolution or PSO."""
    room = Room(req.room_id)
    optimizer = AnchorOptimizer(room, req.n_anchors)

    training_targets = room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.3)

    if req.algorithm == "pso":
        anchors, score, meta = optimizer.optimize_particle_swarm(
            training_targets=training_targets,
            max_iter=req.max_iter,
            seed=req.seed,
        )
    elif req.algorithm == "hybrid_depso":
        from core.obstacles import get_room_obstacles
        obstacles = get_room_obstacles(room)
        anchors, score, meta = optimizer.optimize_hybrid_depso(
            training_targets=training_targets,
            obstacles=obstacles,
            max_iter=req.max_iter,
            seed=req.seed,
        )
    else:
        anchors, score, meta = optimizer.optimize_differential_evolution(
            training_targets=training_targets,
            max_iter=req.max_iter,
            seed=req.seed,
        )

    # Validation evaluation on independent targets
    val_targets = room.sample_uniform_targets(n_samples=40, seed=req.seed)
    eval_val = evaluate_configuration(
        room=room,
        anchors=anchors,
        test_targets=val_targets,
        noise_sigma=0.05,
        seed=req.seed,
    )

    return {
        "room": room.to_dict(),
        "n_anchors": req.n_anchors,
        "anchors": [[round(float(v), 4) for v in a] for a in anchors],
        "objective_score": round(score, 4),
        "metadata": meta,
        "independent_validation_metrics": {
            "mean_error_m": eval_val["mean_error"],
            "rmse_m": eval_val["rmse"],
            "p95_error_m": eval_val["p95_error"],
            "mean_gdop": eval_val["mean_gdop"],
            "mean_vdop": eval_val["mean_vdop"],
            "failed_rate_percent": eval_val["failed_rate_percent"],
        },
    }


@app.post("/api/ablation")
def run_ablation(req: AblationRequest):
    """Runs leave-one-out anchor ablation study."""
    room = Room(req.room_id)
    anchors = np.array(req.anchors, dtype=np.float64)
    targets = room.sample_uniform_targets(n_samples=35, seed=req.seed)

    result = run_ablation_study(
        room=room,
        anchors=anchors,
        test_targets=targets,
        noise_sigma=req.noise_sigma,
        seed=req.seed,
    )
    return result


@app.post("/api/sensitivity")
def run_sensitivity(req: SensitivityRequest):
    """Runs coordinate perturbation sensitivity study."""
    room = Room(req.room_id)
    anchors = np.array(req.anchors, dtype=np.float64)
    targets = room.sample_uniform_targets(n_samples=30, seed=req.seed)

    result = run_coordinate_sensitivity_study(
        room=room,
        anchors=anchors,
        test_targets=targets,
        delta_perturb=req.delta_perturb,
        noise_sigma=req.noise_sigma,
        seed=req.seed,
    )
    return result


@app.post("/api/export")
def export_data(req: ExportRequest):
    """Exports experiment results as formatted JSON or CSV."""
    if req.format == "csv_samples":
        csv_str = ExperimentExporter.to_csv_samples(req.experiment_data)
        return PlainTextResponse(content=csv_str, media_type="text/csv")
    elif req.format == "csv_summary":
        csv_str = ExperimentExporter.to_csv_summary(req.experiment_data.get("results", []))
        return PlainTextResponse(content=csv_str, media_type="text/csv")
    else:  # json
        json_str = ExperimentExporter.to_json(req.experiment_data)
        return PlainTextResponse(content=json_str, media_type="application/json")


# Serve static web directory
web_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
if os.path.exists(web_dir):
    app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.server:app", host="127.0.0.1", port=8000, reload=False)
