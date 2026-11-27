"""
3D Indoor Localization: Anchor Placement Optimization.
Implements global metaheuristic optimization (Differential Evolution and Particle Swarm)
to find anchor coordinates that minimize Geometric Dilution of Precision (GDOP) and localization RMSE
across representative 3D training target positions throughout the room volume.
"""

from typing import Callable, Dict, List, Optional, Tuple
import numpy as np
from scipy.optimize import differential_evolution
from core.geometry import Room
from core.estimator import Multilateration3DEstimator
from core.simulation import generate_measurements


class AnchorOptimizer:
    """
    Optimizes anchor node coordinates within room boundaries
    using global search algorithms (Differential Evolution).
    """

    def __init__(self, room: Room, n_anchors: int = 4):
        self.room = room
        self.n_anchors = max(4, int(n_anchors))
        self.estimator = Multilateration3DEstimator(room)

    def _unpack_anchors(self, x_flat: np.ndarray) -> np.ndarray:
        """Reshapes flat 1D vector of length 3*N into (N, 3) coordinate array."""
        return np.asarray(x_flat, dtype=np.float64).reshape((self.n_anchors, 3))

    def evaluate_gdop_objective(self, x_flat: np.ndarray, training_targets: np.ndarray) -> float:
        """
        Objective function: Mean GDOP across training targets + penalties for degeneracy.
        """
        anchors = self._unpack_anchors(x_flat)
        total_gdop = 0.0
        n_targets = len(training_targets)

        # Minimum distance penalty between any two anchors to prevent overlapping
        min_dist = float("inf")
        for i in range(self.n_anchors):
            for j in range(i + 1, self.n_anchors):
                d = float(np.linalg.norm(anchors[i] - anchors[j]))
                if d < min_dist:
                    min_dist = d

        overlap_penalty = 0.0
        if min_dist < 1.0:
            overlap_penalty = (1.0 - min_dist) * 50.0

        for target in training_targets:
            gdop, hdop, vdop, cond = Multilateration3DEstimator.compute_dop(anchors, target)
            if not np.isfinite(gdop) or gdop > 50.0 or cond > 1e6:
                total_gdop += 100.0  # heavy penalty for degenerate points
            else:
                total_gdop += gdop

        mean_gdop = (total_gdop / n_targets) + overlap_penalty
        return float(mean_gdop)

    def optimize_differential_evolution(
        self,
        training_targets: Optional[np.ndarray] = None,
        max_iter: int = 40,
        pop_size: int = 12,
        seed: Optional[int] = 42,
        callback: Optional[Callable[[np.ndarray, float], None]] = None,
    ) -> Tuple[np.ndarray, float, dict]:
        """
        Runs Differential Evolution to optimize anchor coordinates.

        Why Differential Evolution was selected:
        - The anchor placement search space is non-convex and multi-modal with multiple local minima.
        - The objective surface has symmetries (permuting anchor indices yields identical geometry).
        - Standard gradient descent easily gets trapped in coplanar or collinear local minima.
        - Differential Evolution uses vector differences for mutation, effectively exploring
          coordinate combinations while strictly respecting box bounds [0, Lx] x [0, Ly] x [0, Lz].
        """
        if training_targets is None:
            # Generate a 3D grid of training targets (e.g. 3x3x3 = 27 points)
            training_targets = self.room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.3)

        # Construct bounds for each coordinate: [0, Lx], [0, Ly], [0, Lz]
        bounds = []
        margin_xy = 0.2
        margin_z = 0.2
        for _ in range(self.n_anchors):
            bounds.append((margin_xy, self.room.length - margin_xy))
            bounds.append((margin_xy, self.room.width - margin_xy))
            bounds.append((margin_z, self.room.height - margin_z))

        def cost_fn(x):
            return self.evaluate_gdop_objective(x, training_targets)

        # Scipy DE callback wrapper
        history = []

        def de_callback(xk, convergence):
            score = cost_fn(xk)
            history.append(score)
            if callback:
                callback(self._unpack_anchors(xk), score)

        res = differential_evolution(
            cost_fn,
            bounds=bounds,
            strategy="best1bin",
            maxiter=max_iter,
            popsize=pop_size,
            tol=1e-3,
            mutation=(0.5, 1.0),
            recombination=0.7,
            seed=seed,
            callback=de_callback,
            polish=True,
            workers=1,
        )

        best_anchors = self._unpack_anchors(res.x)
        best_score = float(res.fun)

        meta = {
            "algorithm": "Differential Evolution (best1bin)",
            "iterations": int(res.nit),
            "function_evaluations": int(res.nfev),
            "success": bool(res.success),
            "message": str(res.message),
            "best_gdop_objective": round(best_score, 4),
            "convergence_history": [round(h, 3) for h in history[-10:]],
            "training_samples_count": len(training_targets),
            "why_selected": (
                "Differential Evolution is a global stochastic direct-search metaheuristic. "
                "It handles non-convex, multimodal bounded optimization without gradient information, "
                "preventing convergence to coplanar traps that cripple vertical GDOP."
            ),
        }

        return best_anchors, best_score, meta

    def optimize_particle_swarm(
        self,
        training_targets: Optional[np.ndarray] = None,
        n_particles: int = 25,
        max_iter: int = 35,
        seed: Optional[int] = 42,
    ) -> Tuple[np.ndarray, float, dict]:
        """
        Fast Particle Swarm Optimization (PSO) alternative for anchor placement.
        Useful for rapid interactive optimization.
        """
        if training_targets is None:
            training_targets = self.room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.3)

        rng = np.random.default_rng(seed)
        dim = 3 * self.n_anchors

        lb = np.array([0.2, 0.2, 0.2] * self.n_anchors, dtype=np.float64)
        ub = np.array([self.room.length - 0.2, self.room.width - 0.2, self.room.height - 0.2] * self.n_anchors, dtype=np.float64)

        # Initialize particles
        particles = rng.uniform(lb, ub, size=(n_particles, dim))
        velocities = rng.uniform(-0.5, 0.5, size=(n_particles, dim))
        pbest = particles.copy()
        pbest_scores = np.array([self.evaluate_gdop_objective(p, training_targets) for p in particles])

        gbest_idx = int(np.argmin(pbest_scores))
        gbest = pbest[gbest_idx].copy()
        gbest_score = float(pbest_scores[gbest_idx])

        w = 0.7   # inertia
        c1 = 1.4  # cognitive
        c2 = 1.4  # social

        history = [gbest_score]

        for it in range(max_iter):
            r1 = rng.uniform(0, 1, size=(n_particles, dim))
            r2 = rng.uniform(0, 1, size=(n_particles, dim))

            velocities = w * velocities + c1 * r1 * (pbest - particles) + c2 * r2 * (gbest - particles)
            particles = np.clip(particles + velocities, lb, ub)

            for i in range(n_particles):
                score = self.evaluate_gdop_objective(particles[i], training_targets)
                if score < pbest_scores[i]:
                    pbest[i] = particles[i].copy()
                    pbest_scores[i] = score
                    if score < gbest_score:
                        gbest = particles[i].copy()
                        gbest_score = score

            history.append(gbest_score)

        best_anchors = self._unpack_anchors(gbest)
        meta = {
            "algorithm": "Particle Swarm Optimization (PSO)",
            "iterations": max_iter,
            "particles": n_particles,
            "best_gdop_objective": round(gbest_score, 4),
            "convergence_history": [round(h, 3) for h in history[-10:]],
            "training_samples_count": len(training_targets),
            "why_selected": "PSO enables rapid parallel exploration of spatial configurations across coordinate dimensions.",
        }

        return best_anchors, gbest_score, meta
