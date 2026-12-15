# Colombia governance, simulation and proposal architecture

**Status:** design reference, not a description of a completed end-to-end
system. The current working outcome is the synthetic-first 12-month paid-work
transition prototype. See [`docs/PROJECT_STATUS_AND_NEXT_STEPS.md`](docs/PROJECT_STATUS_AND_NEXT_STEPS.md)
for implemented pieces, open gaps, and the current work order. Network, NN,
wind-tunnel engine, and financial calculations are not one validated pipeline.

This document defines the implementation boundary between observed data,
semantic analysis, simulations and future project proposals. It is intended to
be implemented incrementally; it is not a claim that the current API already
contains every required field.

## System boundary

```text
API / raw files
    |
    v
Evidence snapshot
    |
    +--> canonical nodes + typed incidence hypergraph
    |
    +--> semantic evidence records
    |
    +--> governance diagnostics
              |
              v
        scenario engine
              |
              v
        proposal design and comparison
```

The raw API snapshot remains authoritative. Derived files must retain source
IDs and the snapshot identifier. Hypothetical scenario records must never be
written into observed exports.

## Evidence contract

Every relationship or claim used by downstream code should carry:

| Field | Meaning |
|---|---|
| `snapshot_id` | Extraction timestamp or immutable snapshot identifier |
| `source_endpoint` | API collection |
| `source_record_id` | Native record ID |
| `source_field` | Field containing the evidence |
| `evidence_type` | `direct_api_record`, `direct_api_relation`, `structured_field`, `qualitative_claim`, `semantic_similarity`, `scenario_assumption` |
| `is_observed` | True only for source evidence |
| `is_inferred` | True for semantic or analytical links |
| `confidence` | Confidence in extraction/inference, not impact |
| `review_status` | `unreviewed`, `machine_checked`, `human_reviewed`, `rejected` |

No downstream score should silently combine direct evidence and semantic
inference without preserving these fields.

## Canonical ecosystem model

The current hypergraph tables are the first implementation:

- `analysis/hypergraph_nodes.csv`
- `analysis/hypergraph_incidence.csv`

Required node fields:

```text
node_id
node_type
label
native_id
source_endpoint
is_observed
is_inferred
```

Required incidence fields:

```text
hyperedge_id
hyperedge_type
source_endpoint
source_record_id
node_id
node_type
role
event_date
evidence_type
evidence_confidence
is_observed
is_inferred
```

The current graph is binary and unweighted. A future weighting policy must be
versioned separately rather than retrofitted invisibly.

## Semantic evidence model

Semantic processing should create a separate table, not mutate the direct
incidence graph:

```text
semantic_id
snapshot_id
source_record_id
source_endpoint
source_field
source_sentence
text_language
text_hash
semantic_unit_type
subject_text
operator_text
object_text
context_text
claim_type
modality
polarity
theme_id
embedding_id
similarity_method
confidence
evidence_type
is_observed
is_inferred
review_status
```

Recommended `claim_type` values:

```text
need
capacity
constraint
proposed_action
expected_outcome
reported_outcome
measured_outcome
causal_claim
```

Recommended `evidence_type` values:

```text
qualitative_claim
numeric_kpi
semantic_similarity
human_annotation
```

For example, a prototype description saying that an intervention increased
sales is a `reported_outcome` / `qualitative_claim` until a follow-up measure
verifies it. An SDG label is an alignment relation, not an outcome claim.

## Semantic-space analysis

Use three separate semantic operations:

### Retrieval

Embed a user objective and retrieve relevant needs, capacities, prototypes and
ideas using cosine similarity:

```text
similarity(a, b) = dot(a, b) / (norm(a) * norm(b))
```

Retrieval proposes evidence to inspect; it does not create a historical
relationship.

### Theme discovery

Cluster embeddings or use a controlled vocabulary. Store the method,
parameters and representative source records. A theme is useful only after a
human review of representative texts.

### Claim extraction

Extract subject/action/object/context structures using Graphbrain or another
parser. Preserve the original sentence, parser version and confidence.
Negation, modality and time must be retained so “aims to create jobs” is not
converted into “created jobs”.

Semantic edges should be stored separately from direct API edges:

```text
semantic_similarity: inferred
API relation: observed
Graphbrain claim: qualitative_claim
```

## Scenario input contract

A scenario is a copy-on-write transformation of an evidence snapshot. A
minimal scenario file is:

```json
{
  "scenario_id": "job-creation-necocli-001",
  "base_snapshot_id": "2026-10-08T00:00:00Z",
  "objective": {
    "code": "job_creation",
    "description": "Improve job creation in the target region",
    "target_zones": ["zone:37"],
    "target_groups": ["young_people", "women"],
    "time_horizon_months": 24
  },
  "interventions": [
    {
      "type": "add_actor_membership",
      "target_hyperedge": "networks:63",
      "node_id": "external_entity:candidate",
      "role": "partner",
      "status": "hypothetical"
    }
  ],
  "assumptions": [
    {
      "name": "co_creation_to_prototype_rate",
      "value": 0.25,
      "lower": 0.10,
      "upper": 0.40,
      "unit": "proportion",
      "source": "user_assumption"
    }
  ]
}
```

Scenario interventions are additions, removals or attribute changes. They
must be validated before execution and must not alter raw or processed source
tables.

Initial intervention types:

```text
add_actor_membership
add_zone_membership
add_topic_membership
add_stage_link
add_cocreation_session
add_measurement_requirement
change_conversion_assumption
```

## Simulation output contract

Every simulation should return:

```text
scenario_id
base_snapshot_id
assumption_hash
baseline_metrics
scenario_metrics
metric_deltas
changed_nodes
changed_hyperedges
new_inferences
warnings
```

The first metrics should be structural and auditable:

```text
zone_coverage
network_coverage
actor_count_by_role
isolated_node_count
connected_components
stage_reachability
topic_coverage
measurement_readiness
coordination_concentration
```

Do not produce job, income or wellbeing forecasts until baselines, targets,
follow-up dates and outcome definitions are available.

## Proposal design contract

A proposal is not a predicted project. It is an evidence-backed design
alternative with explicit assumptions:

```text
proposal_id
scenario_id
objective
target_zones
target_groups
observed_needs
relevant_capacities
candidate_partners
missing_roles
proposed_activities
expected_outputs
intended_outcomes
measurement_plan
risks
equity_checks
evidence_gaps
alternatives
```

Proposal comparison should expose separate dimensions:

```text
need_relevance
partner_complementarity
zone_coverage
implementation_feasibility
measurement_readiness
equity_contribution
concentration_risk
evidence_gap
```

An optional composite score can be added later, but the component values must
remain visible and the weights must be user-editable.

## Execution order

1. Freeze an evidence snapshot.
2. Build or refresh the canonical hypergraph.
3. Run data-quality and missingness diagnostics.
4. Extract semantic evidence into a separate table.
5. Review themes and claims on a sample.
6. Convert a user objective into a structured scenario input.
7. Apply only explicit hypothetical interventions.
8. Recompute structural governance metrics.
9. Generate multiple proposal alternatives.
10. Present evidence, assumptions, uncertainty and risks for human review.

This ordering prevents the most dangerous failure mode: using a semantic
similarity or a visual centrality score as if it were measured social impact.
