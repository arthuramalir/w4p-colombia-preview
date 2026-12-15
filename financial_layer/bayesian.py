"""Gaussian view assimilation, separate from outcome prediction and allocation."""
import numpy as np
from financial_layer.black_litterman import posterior


def update_beliefs(mean, covariance, weights, value, view_sd):
    """Assimilate one independent noisy linear view; SD and means share units.

    Covariance describes uncertainty about parameters, not realised outcomes.
    Repeated assimilation of the same evidence is not supported by this API.
    """
    mean = np.asarray(mean, dtype=float)
    covariance = np.asarray(covariance, dtype=float)
    weights = np.asarray(weights, dtype=float)
    if mean.ndim != 1 or covariance.shape != (mean.size, mean.size) or weights.shape != mean.shape:
        raise ValueError("Mean, covariance and view dimensions must agree.")
    if not all(np.isfinite(x).all() for x in (mean, covariance, weights)) or not np.isfinite([value, view_sd]).all():
        raise ValueError("Inputs must be finite.")
    if view_sd <= 0 or not np.any(weights):
        raise ValueError("View SD must be positive and its weights nonzero.")
    if not np.allclose(covariance, covariance.T) or np.linalg.eigvalsh(covariance).min() < -1e-10:
        raise ValueError("Prior covariance must be symmetric positive semidefinite.")
    updated = posterior(mean, covariance, weights.reshape(1, -1), [value], [[view_sd ** 2]])
    return updated['mean'], updated['mean_covariance']
