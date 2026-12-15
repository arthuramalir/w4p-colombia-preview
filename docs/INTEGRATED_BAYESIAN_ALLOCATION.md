# Integrated Bayesian portfolio allocation

Update, 2 December 2026: the inference kernel now supports joint numerical
views and full prior/view covariance. The default presentation still uses its
single-view fixture. See `BLACK_LITTERMAN_FORMULATION.md` for the formal model,
covariance meanings, classical benchmark option and multi-view numerical API.

Open Decisions → Bayesian allocation, route `/bayesian-allocation` in the
existing governance dashboard. The original workbench and financial package
engine remain available and link to this calculation.

## One input contract

`financial_layer/data/bayesian_fixture_v1.json` is the versioned synthetic
fixture. It defines three disjoint hypothetical cohorts of 60 people not in
paid work at baseline, a 12-month horizon and continuation comparator, nominal
COP grant prices, quantity-times-price costs, four underlying outcome priors,
four package mappings, a single independent numerical view, and constraints.
The cohorts are not the existing 480-person cohort or the 120-person care pilot.

T (COP 18M) and TC (COP 24M) serve the same cohort and are mutually exclusive.
E (COP 18M) and M (COP 12M) each serve a separate cohort. TC includes exactly
the T cost lines plus COP 6M care costs. These amounts include specified
synthetic delivery and evaluation lines; they are not local quotes.

## Update and allocation

Underlying parameters are training effect, incremental care effect, enterprise
effect and market effect, measured in additional 12-month paid-work outcomes
relative to continuation. Prior means are [4,1,6,3], SDs [1.5,2,2,1.2]. Underlying
uncertainties are independent. The package mapping sets TC = training + care;
it induces covariance between T and TC without inventing an arbitrary package
correlation matrix. All Gaussian distributions are unbounded approximations.
No realised-outcome variability or participant prediction model is claimed.

The default hypothetical view is care increment = 7 with SD 1, independent of
prior evidence. The existing `update_beliefs` kernel gives posterior care mean
5.8 and variance 0.8. Disabling the view leaves beliefs unchanged. Each
sensitivity row updates the original prior independently, never repeatedly.

The integration adapts mapped package means to the existing financial engine's
effect-pp interface. Its low/base/high compatibility rows deliberately repeat
the same mean: they are not probabilistic bounds and are not exposed as such.
`enumerate_employment_portfolios` now accepts optional mutually exclusive groups;
existing callers retain their behaviour. Prior and posterior use identical
feasibility constraints, grant accounting and enumeration. Joint portfolio SDs
are computed separately as sqrt(x' C x), retaining mapped covariance.

At COP 36M, the prior selects T + E (10 additional outcomes). After the view,
TC + M leads (12.8). The gain from reallocating under updated beliefs is 2.8
relative to keeping T + E under those same beliefs. Around view SD sqrt(8),
the two allocations tie; deterministic stable ordering is only a display
tie-break. Weaker views retain T + E. The objective maximises expected outcomes,
then prefers lower cost for a mean tie. It does not penalise uncertainty or
value non-employment benefits. All feasible alternatives remain inspectable.

## Evidence and snapshots

The run includes a parameter register identifying the synthetic priors and
view. No documentary barrier is converted to an effect and no NLP or graph
reference is represented as a verified numerical estimate. Future evidence can
replace inputs through this contract without combining incompatible cohorts.

Download or save the complete run: fixture ID/hash, full effective inputs,
overrides, parameter register, mapping, prior/posterior covariance, all feasible
portfolios, selected results, decision rule and sensitivity. Content integrity
uses the existing snapshot digest; unique exclusive-create local files live
under git-ignored `analysis/governance_cases/bayesian_allocation/`. Snapshots
are local drafts, not funding approvals or an authenticated shared record system.

## Validation

`python -m pytest tests/test_integrated_portfolio.py tests/test_parameter_register.py tests/test_bayesian_portfolio.py -q`

Checks include hand-calculated posterior values, independently enumerated
feasibility, cost reconciliation, cohort exclusions, confidence sensitivity,
zero budget, disabled/weak views, invalid input contracts, snapshot reproduction,
and real multipage Streamlit navigation and controls.
