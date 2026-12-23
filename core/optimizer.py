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
from core.obstacles import (
    ObstacleBox,
    compute_nlos_matrix,
    anchor_mounting_penalty,
    anchor_obstacle_penalty,
)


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

    def evaluate_cof_gdop_objective(
        self,
        x_flat: np.ndarray,
        training_targets: np.ndarray,
        obstacles: Optional[List[ObstacleBox]] = None,
        lambda_vdop: float = 0.65,
        lambda_p95: float = 0.25,
        lambda_nlos: float = 3.50,
        lambda_mount: float = 0.45,
        wall_tolerance_m: float = 0.50,
    ) -> float:
        """
        Novelty 2: Ceiling-Aware, Obstacle-NLOS & Installation-Feasibility Multi-Objective
        Fitness Function (COF-GDOP).

        J(A) = mean(GDOP) + lambda_v * mean(VDOP) + lambda_95 * P95(GDOP)
               + lambda_nlos * mean(NLOS_fraction) + lambda_mount * mount_penalty
               + separation_penalty + obstacle_collision_penalty

        When evaluating obstacle-free layouts, set obstacles=None (or []).
        When evaluating unconstrained theoretical layouts, set lambda_mount=0.0.
        """
        anchors = self._unpack_anchors(x_flat)
        n_targets = len(training_targets)

        # 1. Minimum inter-anchor separation penalty (prevent clustering)
        min_dist = float("inf")
        for i in range(self.n_anchors):
            for j in range(i + 1, self.n_anchors):
                d = float(np.linalg.norm(anchors[i] - anchors[j]))
                if d < min_dist:
                    min_dist = d
        overlap_penalty = (1.0 - min_dist) * 50.0 if min_dist < 1.0 else 0.0

        # 2. Obstacle ray-AABB NLOS fraction & collision penalty
        obs_collision_penalty = 0.0
        nlos_fracs = np.zeros(n_targets, dtype=np.float64)
        is_nlos = None
        if obstacles:
            obs_collision_penalty = 200.0 * anchor_obstacle_penalty(anchors, obstacles, clearance_m=0.15)
            is_nlos, _, _ = compute_nlos_matrix(anchors, training_targets, obstacles)
            nlos_fracs = np.mean(is_nlos, axis=1)

        # 3. LOS-weighted GDOP/VDOP: if <4 LOS anchors remain for a target, compute
        #    full DOP and add a heavy LOS-shortage penalty (mirrors real NLOS degradation).
        gdops = np.empty(n_targets, dtype=np.float64)
        vdops = np.empty(n_targets, dtype=np.float64)
        los_shortage = 0.0

        for idx, target in enumerate(training_targets):
            if is_nlos is not None:
                los_mask = ~is_nlos[idx]
                if int(np.sum(los_mask)) >= 4:
                    gd, _, vd, cond = Multilateration3DEstimator.compute_dop(anchors[los_mask], target)
                else:
                    gd, _, vd, cond = Multilateration3DEstimator.compute_dop(anchors, target)
                    los_shortage += 4.0 - int(np.sum(los_mask))
            else:
                gd, _, vd, cond = Multilateration3DEstimator.compute_dop(anchors, target)

            if not np.isfinite(gd) or gd > 50.0 or cond > 1e6:
                gdops[idx] = 60.0
                vdops[idx] = 60.0
            else:
                gdops[idx] = gd
                vdops[idx] = min(vd, 60.0) if np.isfinite(vd) else 60.0

        mean_gdop = float(np.mean(gdops))
        mean_vdop = float(np.mean(vdops))
        p95_gdop = float(np.percentile(gdops, 95))
        mean_nlos = float(np.mean(nlos_fracs))
        mount_pen = anchor_mounting_penalty(anchors, self.room, wall_tolerance_m=wall_tolerance_m) if lambda_mount > 0.0 else 0.0
        los_shortage_pen = 1.8 * (los_shortage / n_targets)

        return float(
            mean_gdop
            + lambda_vdop * mean_vdop
            + lambda_p95 * p95_gdop
            + lambda_nlos * mean_nlos
            + lambda_mount * mount_pen
            + los_shortage_pen
            + overlap_penalty
            + obs_collision_penalty
        )

    def optimize_particle_swarm_cost(
        self,
        cost_fn: Callable[[np.ndarray], float],
        pop_size: int = 24,
        max_iter: int = 40,
        seed: Optional[int] = 42,
        w_start: float = 0.9,
        w_end: float = 0.4,
    ) -> Tuple[np.ndarray, float, dict]:
        """Standard Particle Swarm Optimization (PSO) over an arbitrary objective cost_fn."""
        rng = np.random.default_rng(seed)
        dim = 3 * self.n_anchors
        lb = np.array([0.2, 0.2, 0.2] * self.n_anchors, dtype=np.float64)
        ub = np.array([self.room.length - 0.2, self.room.width - 0.2, self.room.height - 0.2] * self.n_anchors, dtype=np.float64)

        particles = rng.uniform(lb, ub, size=(pop_size, dim))
        vmax = 0.20 * (ub - lb)
        velocities = rng.uniform(-0.5 * vmax, 0.5 * vmax, size=(pop_size, dim))
        pbest = particles.copy()
        pbest_scores = np.array([cost_fn(p) for p in particles], dtype=np.float64)
        nfe = pop_size

        gbest_idx = int(np.argmin(pbest_scores))
        gbest = pbest[gbest_idx].copy()
        gbest_score = float(pbest_scores[gbest_idx])
        history = [gbest_score]

        c1, c2 = 1.49445, 1.49445
        for it in range(max_iter):
            w = w_start - (w_start - w_end) * (it / max(1, max_iter - 1))
            r1 = rng.uniform(0.0, 1.0, size=(pop_size, dim))
            r2 = rng.uniform(0.0, 1.0, size=(pop_size, dim))
            velocities = np.clip(
                w * velocities + c1 * r1 * (pbest - particles) + c2 * r2 * (gbest - particles),
                -vmax, vmax,
            )
            particles = np.clip(particles + velocities, lb, ub)
            for i in range(pop_size):
                score = cost_fn(particles[i])
                nfe += 1
                if score < pbest_scores[i]:
                    pbest[i] = particles[i].copy()
                    pbest_scores[i] = score
                    if score < gbest_score:
                        gbest = particles[i].copy()
                        gbest_score = score
            history.append(gbest_score)

        return self._unpack_anchors(gbest), gbest_score, {
            "algorithm": "PSO (Linear Inertia Decay)",
            "iterations": max_iter,
            "population_size": pop_size,
            "function_evaluations": nfe,
            "best_objective": round(gbest_score, 4),
            "convergence_history": [round(float(h), 4) for h in history],
        }

    def optimize_de_cost(
        self,
        cost_fn: Callable[[np.ndarray], float],
        pop_size: int = 24,
        max_iter: int = 40,
        seed: Optional[int] = 42,
        F: float = 0.65,
        CR: float = 0.80,
    ) -> Tuple[np.ndarray, float, dict]:
        """Standard Differential Evolution (DE/best/1/bin) over an arbitrary cost_fn with exact NFE parity."""
        rng = np.random.default_rng(seed)
        dim = 3 * self.n_anchors
        lb = np.array([0.2, 0.2, 0.2] * self.n_anchors, dtype=np.float64)
        ub = np.array([self.room.length - 0.2, self.room.width - 0.2, self.room.height - 0.2] * self.n_anchors, dtype=np.float64)

        pop = rng.uniform(lb, ub, size=(pop_size, dim))
        scores = np.array([cost_fn(x) for x in pop], dtype=np.float64)
        nfe = pop_size

        best_idx = int(np.argmin(scores))
        best = pop[best_idx].copy()
        best_score = float(scores[best_idx])
        history = [best_score]

        for _ in range(max_iter):
            for i in range(pop_size):
                idxs = [k for k in range(pop_size) if k != i]
                r1, r2 = rng.choice(idxs, size=2, replace=False)
                mutant = best + F * (pop[r1] - pop[r2])
                cross = rng.uniform(0.0, 1.0, size=dim) < CR
                j_rand = int(rng.integers(0, dim))
                cross[j_rand] = True
                trial = np.where(cross, mutant, pop[i])
                trial = np.clip(trial, lb, ub)
                t_score = cost_fn(trial)
                nfe += 1
                if t_score <= scores[i]:
                    pop[i] = trial
                    scores[i] = t_score
                    if t_score < best_score:
                        best = trial.copy()
                        best_score = float(t_score)
            history.append(best_score)

        return self._unpack_anchors(best), best_score, {
            "algorithm": "DE (DE/best/1/bin)",
            "iterations": max_iter,
            "population_size": pop_size,
            "function_evaluations": nfe,
            "best_objective": round(best_score, 4),
            "convergence_history": [round(float(h), 4) for h in history],
        }

    def optimize_hybrid_depso(
        self,
        training_targets: Optional[np.ndarray] = None,
        obstacles: Optional[List[ObstacleBox]] = None,
        cost_fn: Optional[Callable[[np.ndarray], float]] = None,
        pop_size: int = 24,
        max_iter: int = 40,
        seed: Optional[int] = 42,
        lambda_vdop: float = 0.65,
        lambda_p95: float = 0.25,
        lambda_nlos: float = 3.50,
        lambda_mount: float = 0.45,
        stagnation_limit: int = 4,
    ) -> Tuple[np.ndarray, float, dict]:
        """
        Novelty 1: Adaptive Hybrid DE-PSO (A-DEPSO) with Stagnation-Triggered Operator Switching.

        Mechanistic Rationale (combining complementary strengths of DE and PSO):
        - Each iteration runs an adaptive phase balancing PSO velocity-guided local exploitation
          (linearly decaying inertia w: 0.9 -> 0.4, social + cognitive attraction toward pbest/gbest)
          with DE vector-difference mutation & binomial crossover (DE/current-to-best/1/bin) to
          escape multimodal coplanar/collinear local minima.
        - When gbest stagnates for >= stagnation_limit consecutive iterations, the DE mutation
          probability P_DE surges (diversity rescue) and the worst 20% of particles undergo
          differential perturbation + vertical Z-staggering injection.
        - Crucially, every iteration evaluates EXACTLY pop_size candidate solutions, ensuring
          a strictly fair, equal-NFE comparison against standalone DE and standalone PSO.
        """
        if training_targets is None:
            training_targets = self.room.sample_grid_targets(nx=3, ny=3, nz=3, margin=0.3)

        if cost_fn is None:
            def cost_fn(x):
                return self.evaluate_cof_gdop_objective(
                    x,
                    training_targets=training_targets,
                    obstacles=obstacles,
                    lambda_vdop=lambda_vdop,
                    lambda_p95=lambda_p95,
                    lambda_nlos=lambda_nlos,
                    lambda_mount=lambda_mount,
                )

        rng = np.random.default_rng(seed)
        dim = 3 * self.n_anchors
        lb = np.array([0.2, 0.2, 0.2] * self.n_anchors, dtype=np.float64)
        ub = np.array([self.room.length - 0.2, self.room.width - 0.2, self.room.height - 0.2] * self.n_anchors, dtype=np.float64)
        vmax = 0.20 * (ub - lb)

        # Initialize population with mild vertical-diversity seeding (half low, half high)
        particles = rng.uniform(lb, ub, size=(pop_size, dim))
        for i in range(pop_size // 2):
            for a_idx in range(self.n_anchors):
                z_col = 3 * a_idx + 2
                if a_idx % 2 == 0:
                    particles[i, z_col] = rng.uniform(0.25, 0.85)
                else:
                    particles[i, z_col] = rng.uniform(self.room.height - 0.75, self.room.height - 0.15)
        particles = np.clip(particles, lb, ub)

        velocities = rng.uniform(-0.5 * vmax, 0.5 * vmax, size=(pop_size, dim))
        pbest = particles.copy()
        pbest_scores = np.array([cost_fn(p) for p in particles], dtype=np.float64)
        nfe = pop_size

        gbest_idx = int(np.argmin(pbest_scores))
        gbest = pbest[gbest_idx].copy()
        gbest_score = float(pbest_scores[gbest_idx])
        history = [gbest_score]
        p_de_history = []

        c1, c2 = 1.49445, 1.49445
        stagnation_count = 0
        de_steps = 0
        pso_steps = 0

        for it in range(max_iter):
            progress = it / max(1, max_iter - 1)
            w = 0.90 - 0.50 * progress
            # Early exploration favors DE; later convergence blends PSO exploitation,
            # while stagnation dynamically boosts DE mutation probability.
            base_p_de = 0.65 - 0.30 * progress
            p_de = min(0.90, base_p_de + 0.30) if stagnation_count >= stagnation_limit else base_p_de
            F_dyn = rng.uniform(0.45, 0.85) if stagnation_count < stagnation_limit else rng.uniform(0.65, 1.0)
            CR = 0.80 if stagnation_count < stagnation_limit else 0.90
            p_de_history.append(round(float(p_de), 3))

            improved_this_iter = False
            worst_threshold = float(np.percentile(pbest_scores, 80))

            for i in range(pop_size):
                use_de = (rng.uniform() < p_de) or (stagnation_count >= stagnation_limit and pbest_scores[i] >= worst_threshold)
                if use_de:
                    # DE/current-to-best/1/bin operator acting on personal-best memory
                    idxs = [k for k in range(pop_size) if k != i]
                    r1, r2 = rng.choice(idxs, size=2, replace=False)
                    mutant = pbest[i] + F_dyn * (gbest - pbest[i]) + F_dyn * (pbest[r1] - pbest[r2])
                    cross = rng.uniform(0.0, 1.0, size=dim) < CR
                    cross[int(rng.integers(0, dim))] = True
                    cand = np.where(cross, mutant, pbest[i])
                    cand = np.clip(cand, lb, ub)
                    # Sync velocity vector with accepted displacement for momentum continuity
                    new_vel = np.clip(cand - particles[i], -vmax, vmax)
                    de_steps += 1
                else:
                    # Standard cognitive-social PSO velocity update
                    r1 = rng.uniform(0.0, 1.0, size=dim)
                    r2 = rng.uniform(0.0, 1.0, size=dim)
                    new_vel = np.clip(
                        w * velocities[i] + c1 * r1 * (pbest[i] - particles[i]) + c2 * r2 * (gbest - particles[i]),
                        -vmax, vmax,
                    )
                    cand = np.clip(particles[i] + new_vel, lb, ub)
                    pso_steps += 1

                score = cost_fn(cand)
                nfe += 1

                if use_de:
                    # Elitist DE selection on pbest memory
                    if score < pbest_scores[i]:
                        particles[i] = cand
                        velocities[i] = new_vel
                        pbest[i] = cand.copy()
                        pbest_scores[i] = score
                else:
                    particles[i] = cand
                    velocities[i] = new_vel
                    if score < pbest_scores[i]:
                        pbest[i] = cand.copy()
                        pbest_scores[i] = score

                if score < gbest_score - 1e-6:
                    gbest = cand.copy()
                    gbest_score = float(score)
                    improved_this_iter = True

            stagnation_count = 0 if improved_this_iter else stagnation_count + 1
            history.append(gbest_score)

        best_anchors = self._unpack_anchors(gbest)
        meta = {
            "algorithm": "Adaptive Hybrid DE-PSO (A-DEPSO)",
            "iterations": max_iter,
            "population_size": pop_size,
            "function_evaluations": nfe,
            "de_operator_steps": de_steps,
            "pso_operator_steps": pso_steps,
            "best_objective": round(gbest_score, 4),
            "best_gdop_objective": round(gbest_score, 4),
            "convergence_history": [round(float(h), 4) for h in history],
            "p_de_schedule": p_de_history,
            "training_samples_count": len(training_targets),
            "why_selected": (
                "Adaptive Hybrid DE-PSO integrates PSO's rapid velocity-driven exploitation with "
                "DE/current-to-best/1/bin vector-difference exploration and stagnation-triggered "
                "diversity rescue to avoid premature coplanar convergence under strict evaluation budgets."
            ),
        }
        return best_anchors, gbest_score, meta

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
