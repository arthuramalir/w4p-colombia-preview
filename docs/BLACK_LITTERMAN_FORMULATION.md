# Black–Litterman-type ecosystem allocation formulation

2 December 2026. Implemented in `financial_layer/black_litterman.py` and connected
to `run_allocation` in `financial_layer/integrated_portfolio.py`. The previous
single-view function is a compatibility wrapper. Existing presentation controls
still expose the single-view experiment; multiple views are available through
the numerical API, not yet through a new UI editor.

## Quantities and units

Let mu be expected additional paid-work outcomes at 12 months for specified
cohorts versus continuation. Use underlying parameters z for training, the
incremental care effect, enterprise and market effects. Package effects are A z,
where TC = training + care, and training variants are mutually exclusive.
Population disjointness and package exclusions remain explicit fixture contracts.

Prior: z ~ N(pi, C0). Views: q = P z + epsilon, epsilon ~ N(0, Omega).
Prior errors and view errors are independent in this implementation. Omega may
be non-diagonal when views share evidence. View ordering, parameter ordering,
units and population/horizon scope must agree. Duplicate observations must not
be encoded as independent views. A document reliability label is not a variance.

Posterior mean:
    m = pi + C0 P' (P C0 P' + Omega)^(-1) (q - P pi)
Posterior parameter covariance:
    M = C0 - C0 P' (P C0 P' + Omega)^(-1) P C0

The implementation uses linear solves and accepts positive-semidefinite C0.
Omega must be positive definite; invalid or singular covariance is rejected,
without silent jitter. No-view input returns the prior. Absolute views use a
single parameter row. Relative views use a difference row, or a row of A to
express a package view. Correlated views update jointly, not by repeatedly
reusing a prior already conditioned on the same evidence.

## Relation to classical Black–Litterman

Classical reference: pi = delta Sigma w_ref and C0 = tau Sigma. The implemented
`equilibrium_prior` helper supplies exactly this construction when the user
provides Sigma, benchmark weights, delta and tau. It does not infer these from
network centrality or claim that a historical development allocation is optimal.
That benchmark is justified by an unconstrained quadratic utility; discrete
packages, budget constraints and exclusions alter the optimality conditions.

For ecosystem outcomes, use a defensible evidence/elicitation prior rather than
forcing an equilibrium interpretation. C0 measures uncertainty in expected
effects. A separately supplied Sigma measures conditional realised-outcome
variability. Only under that specified model is predictive covariance Sigma+M.
The optional predictive calculation exists in the kernel; current allocation
still uses expected outcomes and displays parameter uncertainty separately.
No realised-delivery covariance has been calibrated to the project.

## Decision layer

The current decision is max x' A m subject to grant cost <= B, binary x, cohort
overlap exclusions, and continuation. Portfolio parameter variance is x' A M A' x.
This is a BL-type belief model followed by constrained expected-benefit selection.
It is not yet a classical financial mean–variance allocation. A future choice
such as x' A m - lambda/2 x' V x must state whether V means epistemic uncertainty
or predictive outcome risk, and specify the decision-maker's lambda and units.
There is no automatic preference penalty for weak evidence in the current model.

## Numerical API

`posterior(pi,C0,P,q,omega,outcome_covariance=None)` returns posterior means,
parameter covariance, gain and view residuals, plus optional predictive covariance.
`run_allocation(fixture, registered_views=..., prior_mean_covariance=...)` accepts
P, q, omega, unique view IDs, provenance bases and independent_of_prior=True.
Snapshot contracts preserve those matrices for reproduction. Single-view SD
sensitivity remains available for the default view; a multi-view confidence
sweep must specify which entries of Omega change, so no implicit sweep is run.

Current numerical examples remain synthetic. External studies or elicitation
must establish a numerical view and its applicability before an empirical label
is appropriate. NLP supplies scoped propositions and provenance, not calibrated
causal effect estimates from the frequency of a barrier mention.

Primary references:
- He and Litterman, The Intuition Behind Black–Litterman Model Portfolios (1999):
  https://www.cis.upenn.edu/~mkearns/finread/intuition.pdf
- MOSEK Portfolio Optimization Cookbook, estimation error / Black–Litterman:
  https://docs.mosek.com/portfolio-cookbook/estimationerror.html
