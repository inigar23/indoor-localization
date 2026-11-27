"""
3D Indoor Localization: Position Estimation and Geometric Conditioning (GDOP/VDOP).
Implements Linear Least Squares algebraic initialization, bounded Nonlinear Least Squares (NLS)
Levenberg-Marquardt / Trust Region Reflective optimization, Fisher Information Matrix calculation,
and explicit geometric degeneracy detection.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np
from scipy.optimize import least_squares
from core.geometry import Room


@dataclass
class EstimationResult:
    """Detailed results of a 3D localization estimation attempt."""
    estimated_pos: np.ndarray      # Shape (3,) [x, y, z] in metres
    true_pos: np.ndarray           # Shape (3,) [x, y, z] in metres
    error_vector: np.ndarray       # Shape (3,) [dx, dy, dz] in metres
    error_3d: float                # Euclidean distance error ||e|| (m)
    error_horizontal: float        # sqrt(dx^2 + dy^2) (m)
    error_vertical: float          # |dz| (m)
    gdop: float                    # Geometric Dilution of Precision
    hdop: float                    # Horizontal Dilution of Precision
    vdop: float                    # Vertical Dilution of Precision
    condition_number: float        # Condition number of Fisher Information Matrix
    success: bool                  # True if solver converged and geometry is non-degenerate
    failure_reason: str            # Explanation if failed, else ""
    residuals: np.ndarray          # Residual distance differences (m)
    n_iterations: int              # Iterations taken by optimizer

    def to_dict(self) -> dict:
        return {
            "estimated_pos": [round(float(v), 4) for v in self.estimated_pos],
            "true_pos": [round(float(v), 4) for v in self.true_pos],
            "error_vector": [round(float(v), 4) for v in self.error_vector],
            "error_3d": round(float(self.error_3d), 4),
            "error_horizontal": round(float(self.error_horizontal), 4),
            "error_vertical": round(float(self.error_vertical), 4),
            "gdop": round(float(self.gdop), 3) if np.isfinite(self.gdop) else 999.0,
            "hdop": round(float(self.hdop), 3) if np.isfinite(self.hdop) else 999.0,
            "vdop": round(float(self.vdop), 3) if np.isfinite(self.vdop) else 999.0,
            "condition_number": round(float(self.condition_number), 2) if np.isfinite(self.condition_number) else 1e9,
            "success": bool(self.success),
            "failure_reason": self.failure_reason,
            "n_iterations": int(self.n_iterations),
        }


class Multilateration3DEstimator:
    """
    Solves 3D multilateration using algebraic linear initialization
    followed by bounded Nonlinear Least Squares (NLS).
    """

    def __init__(self, room: Room):
        self.room = room

    @staticmethod
    def compute_dop(anchors: np.ndarray, pos: np.ndarray) -> Tuple[float, float, float, float]:
        """
        Computes Dilution of Precision metrics at a given 3D position:
        GDOP, HDOP, VDOP, and condition number of the geometry matrix.

        H = [ (pos - a_i)^T / ||pos - a_i|| ] (unit line-of-sight vectors)
        G = H^T * H (Fisher Information Matrix, dimensionless geometry part)
        Q = G^(-1) = (H^T * H)^(-1) (Covariance geometry multiplier)
        GDOP = sqrt(Tr(Q))
        HDOP = sqrt(Q_11 + Q_22)
        VDOP = sqrt(Q_33)
        """
        pos = np.asarray(pos, dtype=np.float64).reshape(3)
        anchors = np.asarray(anchors, dtype=np.float64)
        M = len(anchors)

        diffs = pos - anchors  # shape (M, 3)
        dists = np.linalg.norm(diffs, axis=1)

        # Guard against target sitting directly on an anchor
        dists = np.maximum(dists, 1e-6)
        H = diffs / dists[:, np.newaxis]  # shape (M, 3)

        # Fisher Information Matrix G = H^T H
        G = H.T @ H  # shape (3, 3)

        cond = float(np.linalg.cond(G))
        det = float(np.linalg.det(G))

        # Check for rank deficiency or extreme ill-conditioning (e.g. coplanar/collinear)
        if cond > 1e6 or det < 1e-8:
            return 999.0, 999.0, 999.0, cond

        try:
            Q = np.linalg.inv(G)
            # Diagonal variances can be negative due to numerical noise if singular
            q00 = max(0.0, float(Q[0, 0]))
            q11 = max(0.0, float(Q[1, 1]))
            q22 = max(0.0, float(Q[2, 2]))

            hdop = float(np.sqrt(q00 + q11))
            vdop = float(np.sqrt(q22))
            gdop = float(np.sqrt(q00 + q11 + q22))
            return gdop, hdop, vdop, cond
        except np.linalg.LinAlgError:
            return 999.0, 999.0, 999.0, 1e9

    def linear_initial_estimate(self, anchors: np.ndarray, distances: np.ndarray) -> np.ndarray:
        """
        Algebraic Linear Least Squares (LLS) estimate.
        Subtracts equation for anchor 1:
        2*(a_i - a_1)^T * p = (d_1^2 - d_i^2) + (||a_i||^2 - ||a_1||^2)
        Yields A * p = b, solved via SVD pseudo-inverse.
        """
        M = len(anchors)
        if M < 4:
            # Underdetermined fallback
            return np.array([self.room.length / 2, self.room.width / 2, self.room.height / 2])

        a1 = anchors[0]
        d1 = distances[0]
        norm_a1_sq = np.dot(a1, a1)

        A = 2.0 * (anchors[1:] - a1)  # shape (M-1, 3)
        b = np.zeros(M - 1, dtype=np.float64)

        for i in range(1, M):
            ai = anchors[i]
            di = distances[i]
            norm_ai_sq = np.dot(ai, ai)
            b[i - 1] = (d1 ** 2 - di ** 2) + (norm_ai_sq - norm_a1_sq)

        try:
            # SVD-based pseudo-inverse solve
            p0, residuals, rank, s = np.linalg.lstsq(A, b, rcond=1e-4)
            # If estimate is completely unphysical (far outside room), clamp or fallback
            if not self.room.contains(p0, margin=5.0):
                return np.array([self.room.length / 2, self.room.width / 2, self.room.height / 2])
            return self.room.clamp(p0)
        except Exception:
            return np.array([self.room.length / 2, self.room.width / 2, self.room.height / 2])

    def estimate(
        self,
        anchors: np.ndarray,
        measured_distances: np.ndarray,
        true_pos: Optional[np.ndarray] = None,
        initial_guess: Optional[np.ndarray] = None,
        enforce_bounds: bool = True,
    ) -> EstimationResult:
        """
        Estimates the 3D position of the target using bounded Nonlinear Least Squares (NLS).

        Objective:
        min_{p in Room} sum_{i=1}^M ( ||p - a_i|| - d_i )^2
        """
        anchors = np.asarray(anchors, dtype=np.float64)
        dists = np.asarray(measured_distances, dtype=np.float64)
        M = len(anchors)

        if M < 4:
            dummy_pos = np.array([self.room.length / 2, self.room.width / 2, self.room.height / 2])
            tp = true_pos if true_pos is not None else dummy_pos
            return EstimationResult(
                estimated_pos=dummy_pos,
                true_pos=tp,
                error_vector=dummy_pos - tp,
                error_3d=float(np.linalg.norm(dummy_pos - tp)),
                error_horizontal=float(np.linalg.norm((dummy_pos - tp)[:2])),
                error_vertical=float(abs((dummy_pos - tp)[2])),
                gdop=999.0,
                hdop=999.0,
                vdop=999.0,
                condition_number=1e9,
                success=False,
                failure_reason=f"Underdetermined: requires >= 4 non-coplanar anchors, got {M}.",
                residuals=np.zeros(M),
                n_iterations=0,
            )

        # 1. Linear initialization
        if initial_guess is not None:
            p0 = np.asarray(initial_guess, dtype=np.float64).copy()
        else:
            p0 = self.linear_initial_estimate(anchors, dists)

        # Residual function for scipy least_squares
        def residual_fn(p: np.ndarray) -> np.ndarray:
            diffs = p - anchors
            predicted_dists = np.linalg.norm(diffs, axis=1)
            return predicted_dists - dists

        # Bound constraints: [0, Lx] x [0, Ly] x [0, Lz]
        if enforce_bounds:
            lb = [0.0, 0.0, 0.0]
            ub = [self.room.length, self.room.width, self.room.height]
            p0_bounded = np.clip(p0, lb, ub)
            method = "trf"  # Trust Region Reflective handles bounds
        else:
            lb = [-np.inf, -np.inf, -np.inf]
            ub = [np.inf, np.inf, np.inf]
            p0_bounded = p0
            method = "trf"

        try:
            res = least_squares(
                residual_fn,
                p0_bounded,
                bounds=(lb, ub),
                method=method,
                ftol=1e-7,
                xtol=1e-7,
                gtol=1e-7,
                max_nfev=300,
                loss="linear",
            )
            estimated_pos = res.x
            residuals = res.fun
            n_iters = res.nfev
            solver_success = res.success
        except Exception as e:
            estimated_pos = p0_bounded
            residuals = residual_fn(p0_bounded)
            n_iters = 0
            solver_success = False

        # Compute DOP metrics at the estimated position
        gdop, hdop, vdop, cond = self.compute_dop(anchors, estimated_pos)

        # Determine true position and errors
        if true_pos is not None:
            tp = np.asarray(true_pos, dtype=np.float64).reshape(3)
        else:
            tp = estimated_pos.copy()

        error_vec = estimated_pos - tp
        err_3d = float(np.linalg.norm(error_vec))
        err_h = float(np.linalg.norm(error_vec[:2]))
        err_v = float(abs(error_vec[2]))

        # Geometric validity and failure conditions
        success = True
        failure_reasons = []

        if not solver_success:
            success = False
            failure_reasons.append("Optimizer failed to converge")

        if cond > 1e7:
            success = False
            failure_reasons.append(f"Geometrically degenerate: condition number {cond:.1e} > 1e7")

        if not self.room.contains(estimated_pos, margin=0.1):
            success = False
            failure_reasons.append("Estimate drifted outside room boundaries")

        if np.any(np.isnan(estimated_pos)) or np.any(np.isinf(estimated_pos)):
            success = False
            failure_reasons.append("Estimate contains NaN or Inf values")

        failure_msg = "; ".join(failure_reasons) if failure_reasons else ""

        return EstimationResult(
            estimated_pos=estimated_pos,
            true_pos=tp,
            error_vector=error_vec,
            error_3d=err_3d,
            error_horizontal=err_h,
            error_vertical=err_v,
            gdop=gdop,
            hdop=hdop,
            vdop=vdop,
            condition_number=cond,
            success=success,
            failure_reason=failure_msg,
            residuals=residuals,
            n_iterations=n_iters,
        )
