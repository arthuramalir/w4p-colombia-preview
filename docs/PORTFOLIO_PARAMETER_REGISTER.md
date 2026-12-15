# Portfolio parameter evidence register

The owner has clarified that this is intended for actual portfolio/ecosystem
management use by the Rockefeller Foundation. This is intended-use context,
not evidence of institutional approval, adoption or production readiness.

The care funding proposal now uses a reusable parameter contract in
`financial_layer/parameter_register.py` and review UI in
`app_pages/parameter_register_ui.py`. Parameters have stable IDs, values,
units, roles and scope. Evidence bases distinguish extracted quantities,
provider quotes/financial records, external evaluation estimates, elicited
judgment, planning assumptions, decision preferences and unresolved inputs.

Session facts are context only, not programme demand or effect estimates.
The incremental employment effect remains null. Extracted facts carry their
source page hash. Manually supplied source and semantic graph references are
annotations, not resolved/verified links. Users record source applicability,
evidence date, accountable reviewer and sensitivity ranges. These ranges are
not interpreted as confidence intervals or Bayesian variances.

A recorded review hashes the exact parameter, including value, unit and scope.
Care planning scope includes the named initiative, demand/service description
and price evidence note. Changing these invalidates previous reviews. Reviews
of assumptions remain assumptions and are never promoted to source evidence.
The interface reports review coverage without a funding approval score.

Downloads and optional local saves include the proposal, derived calculations,
all parameters, review metadata and a content digest. Saves use exclusive
creation with unique names under the existing git-ignored governance-case
directory. Saving a draft does not change source files or legacy care decisions.
These are local snapshots, not an access-controlled institutional record system.
The digest detects content changes; it is not an authenticated signature.

Next integration boundaries: resolve reviewed graph references to live claims,
record quote documents with applicability/expiry, add evidence dependencies,
and admit numerical outcome estimates only with population/comparison/design
and uncertainty contracts. Then connect suitable views to the Bayesian kernel.
No current parameter is automatically assimilated into that kernel.

Validation:
`python -m pytest tests/test_parameter_register.py tests/test_care_planning.py tests/test_care_presentation.py -q`
