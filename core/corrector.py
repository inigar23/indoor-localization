"""
Physics-Guided Geometry-Conditioned Residual Bias Corrector (Novelty 3).

Pure NumPy/SciPy two-stage hybrid estimator:
- Stage 1: Classical LLS + Bounded Trust-Region Reflective (TRF) NLLS produces a physically
           consistent initial position estimate p_hat = (x_hat, y_hat, z_hat), residuals, and DOP.
- Stage 2: A regularized polynomial-interaction + RBF kernel Ridge regressor conditioned strictly
           on physical telemetry [p_hat, GDOP, HDOP, VDOP, range stats, residual RMS, NLOS count]
           learns and subtracts the systematic residual bias (delta_x, delta_y, delta_z) induced by
           coplanar low-ceiling geometry and NLOS excess delays — with ZERO extra barometer/IMU hardware.

Strictly prevents data leakage: scalers and weights are fit only on training frames and evaluated
on unseen held-out test frames (or cross-trajectory transfer across public UWB logs).
"""

from typing import Optional, Tuple
import numpy as np


def extract_physics_features(
    estimated_pos: np.ndarray,
    measured_dists: np.ndarray,
    residuals: np.ndarray,
    gdop: float,
    hdop: float,
    vdop: float,
    nlos_count: Optional[np.ndarray] = None,
) -> np.ndarray:
    """
    Constructs a physically grounded tabular feature vector from Stage-1 NLLS outputs.
    Shape inputs:
        estimated_pos: (N, 3)
        measured_dists: (N, M)
        residuals: (N, M)
        gdop/hdop/vdop: scalar or (N,)
        nlos_count: optional (N,)
    """
    est = np.asarray(estimated_pos, dtype=np.float64)
    dists = np.asarray(measured_dists, dtype=np.float64)
    resids = np.asarray(residuals, dtype=np.float64)
    N = len(est)

    gd = np.clip(np.asarray(gdop, dtype=np.float64).reshape(N), 0.0, 200.0)
    hd = np.clip(np.asarray(hdop, dtype=np.float64).reshape(N), 0.0, 200.0)
    vd = np.clip(np.asarray(vdop, dtype=np.float64).reshape(N), 0.0, 200.0)

    d_mean = np.mean(dists, axis=1)
    d_std = np.std(dists, axis=1)
    d_min = np.min(dists, axis=1)
    d_max = np.max(dists, axis=1)
    r_rms = np.sqrt(np.mean(resids ** 2, axis=1))
    r_max = np.max(np.abs(resids), axis=1)
    r_mean = np.mean(resids, axis=1)

    vdop_ratio = vd / (hd + 1e-6)
    base_feats = [
        est[:, 0], est[:, 1], est[:, 2],
        gd, hd, vd, np.log1p(vd), vdop_ratio,
        d_mean, d_std, d_min, d_max,
        r_rms, r_max, r_mean,
    ]
    if nlos_count is not None:
        base_feats.append(np.asarray(nlos_count, dtype=np.float64).reshape(N))

    X_lin = np.column_stack(base_feats)
    return X_lin


class PhysicsGuidedResidualCorrector:
    """
    Closed-form L2-regularized RBF-enhanced Ridge corrector trained on Stage-1 NLLS residuals:
        target_corrected = p_hat - predicted_error_vec
    """

    def __init__(self, n_centers: int = 40, gamma: float = 0.08, ridge_alpha: float = 1.0, seed: int = 42):
        self.n_centers = n_centers
        self.gamma = gamma
        self.ridge_alpha = ridge_alpha
        self.seed = seed
        self.mu_: Optional[np.ndarray] = None
        self.sigma_: Optional[np.ndarray] = None
        self.centers_: Optional[np.ndarray] = None
        self.weights_: Optional[np.ndarray] = None

    def _design_matrix(self, X_raw: np.ndarray, fit: bool = False) -> np.ndarray:
        if fit:
            self.mu_ = np.mean(X_raw, axis=0)
            self.sigma_ = np.std(X_raw, axis=0)
            self.sigma_[self.sigma_ < 1e-8] = 1.0
        Xs = (X_raw - self.mu_) / self.sigma_
        Xs = np.clip(Xs, -6.0, 6.0)

        if fit:
            rng = np.random.default_rng(self.seed)
            k = min(self.n_centers, len(Xs))
            idx = rng.choice(len(Xs), size=k, replace=False)
            self.centers_ = Xs[idx].copy()

        # Pairwise squared distances to RBF centers
        diff = Xs[:, None, :] - self.centers_[None, :, :]
        sq_dist = np.sum(diff ** 2, axis=2)
        Phi_rbf = np.exp(-self.gamma * sq_dist)

        ones = np.ones((len(Xs), 1), dtype=np.float64)
        return np.hstack([ones, Xs, Phi_rbf])

    def fit(self, X_raw: np.ndarray, error_vectors: np.ndarray) -> "PhysicsGuidedResidualCorrector":
        """Fits weights to predict error_vectors = estimated_pos - true_pos."""
        Phi = self._design_matrix(X_raw, fit=True)
        reg = self.ridge_alpha * np.eye(Phi.shape[1], dtype=np.float64)
        reg[0, 0] = 0.0  # Do not regularize bias intercept
        A = Phi.T @ Phi + reg
        B = Phi.T @ error_vectors
        self.weights_ = np.linalg.solve(A, B)
        return self

    def predict_error(self, X_raw: np.ndarray) -> np.ndarray:
        Phi = self._design_matrix(X_raw, fit=False)
        return Phi @ self.weights_

    def correct(
        self,
        estimated_pos: np.ndarray,
        X_raw: np.ndarray,
        bounds: Optional[Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]]] = None,
        correct_z_only: bool = False,
    ) -> np.ndarray:
        """Applies learned residual bias subtraction to Stage-1 estimates."""
        pred_err = self.predict_error(X_raw)
        corrected = np.asarray(estimated_pos, dtype=np.float64).copy()
        if correct_z_only:
            corrected[:, 2] -= pred_err[:, 2]
        else:
            corrected -= pred_err
        if bounds is not None:
            for axis in range(3):
                corrected[:, axis] = np.clip(corrected[:, axis], bounds[axis][0], bounds[axis][1])
        return corrected
