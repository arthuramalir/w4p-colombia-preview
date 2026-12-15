"""Black–Litterman Gaussian view model with explicit covariance semantics.

Ecosystem use: mu denotes expected incremental outcomes, not financial returns.
Classical use: supply pi = delta Sigma w and C0 = tau Sigma explicitly.
"""
import numpy as np


def _covariance(value, n, label, positive_definite=False):
    matrix = np.asarray(value, dtype=float)
    if matrix.shape != (n, n) or not np.isfinite(matrix).all():
        raise ValueError(f'{label} must be a finite {n} by {n} matrix.')
    if not np.allclose(matrix, matrix.T, atol=1e-10, rtol=1e-10):
        raise ValueError(f'{label} must be symmetric.')
    eigenvalues = np.linalg.eigvalsh(matrix)
    if eigenvalues.min(initial=0) < -1e-10:
        raise ValueError(f'{label} must be positive semidefinite.')
    if positive_definite:
        try:
            np.linalg.cholesky(matrix)
        except np.linalg.LinAlgError as exc:
            raise ValueError(f'{label} must be positive definite. Merge duplicate exact views or revise their uncertainty.') from exc
    return (matrix + matrix.T) / 2


def posterior(prior_mean, prior_mean_covariance, P, q, omega, outcome_covariance=None):
    """mu~N(pi,C0), q|mu~N(P mu,Omega), independent prior/view errors.

    Returns posterior parameter covariance M, not realised-outcome risk.
    Optional predictive covariance Sigma+M requires a separately supplied
    conditional outcome covariance Sigma; its units must match mu squared.
    Empty views return the prior. No matrix inversion or silent jitter is used.
    """
    pi = np.asarray(prior_mean, dtype=float)
    if pi.ndim != 1 or not pi.size or not np.isfinite(pi).all():
        raise ValueError('Prior mean must be a nonempty finite vector.')
    n = pi.size
    C0 = _covariance(prior_mean_covariance, n, 'Prior mean covariance')
    pick = np.asarray(P, dtype=float)
    values = np.asarray(q, dtype=float)
    if pick.ndim != 2 or pick.shape[1] != n or values.shape != (pick.shape[0],):
        raise ValueError('P must have one row per view and one column per parameter; q must match its rows.')
    if not np.isfinite(pick).all() or not np.isfinite(values).all() or np.any(np.all(pick == 0, axis=1)):
        raise ValueError('Views must be finite and every P row must be nonzero.')
    k = pick.shape[0]
    if k:
        Omega = _covariance(omega, k, 'View error covariance', positive_definite=True)
        innovation = values - pick @ pi
        innovation_cov = pick @ C0 @ pick.T + Omega
        gain = np.linalg.solve(innovation_cov, pick @ C0).T
        mean = pi + gain @ innovation
        M = C0 - gain @ pick @ C0
        M = _covariance((M + M.T) / 2, n, 'Posterior mean covariance')
    else:
        if np.asarray(omega).shape != (0, 0):
            raise ValueError('No views require an empty 0 by 0 view covariance.')
        Omega = np.empty((0, 0)); gain = np.empty((n, 0))
        innovation = np.empty(0); innovation_cov = np.empty((0, 0))
        mean, M = pi.copy(), C0.copy()
    result = {'mean': mean, 'mean_covariance': M, 'gain': gain,
              'view_residual_before': innovation, 'view_residual_after': values - pick @ mean,
              'view_innovation_covariance': innovation_cov,
              'predictive_covariance': None}
    if outcome_covariance is not None:
        Sigma = _covariance(outcome_covariance, n, 'Conditional outcome covariance')
        result['predictive_covariance'] = Sigma + M
    return result


def equilibrium_prior(benchmark_weights, outcome_covariance, risk_aversion, tau):
    """Classical unconstrained pi=delta Sigma w, C0=tau Sigma.

    This is an explicit mathematical benchmark construction, not evidence that
    an existing development allocation is efficient. Constraints/costs can
    invalidate its interpretation as an optimum in an ecosystem allocation.
    """
    weights = np.asarray(benchmark_weights, dtype=float)
    if weights.ndim != 1 or not weights.size or not np.isfinite(weights).all():
        raise ValueError('Benchmark weights must be a finite nonempty vector.')
    if not np.isfinite([risk_aversion, tau]).all() or risk_aversion <= 0 or tau <= 0:
        raise ValueError('Risk aversion and tau must be finite and positive.')
    Sigma = _covariance(outcome_covariance, weights.size, 'Outcome covariance')
    return risk_aversion * Sigma @ weights, tau * Sigma
