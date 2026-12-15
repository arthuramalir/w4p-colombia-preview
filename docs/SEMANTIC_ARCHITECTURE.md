# Semantic analysis architecture

Architecture version nested_perspectives_v1, 19 November 2026.

## Implemented flow

Whole-corpus migration now uses `semantic_pipeline/layer.py`. It imports all 2,004 production claims with stable legacy identifiers and adds 20 accepted Listening fields. Sixty production claims receive source-matched accepted enrichment. The resulting 2,024 statements include 80 composed interpretations and 1,944 historical claims awaiting relational interpretation. Pending claims remain accessible through explicitly labelled topic groups. Missing source snapshots reduce accepted enrichment instead of guessing a source match.

Structure & Story and Document themes now default to the shared nested semantic explorer, with their original structural and similarity views accessible by selection. The care example exports its care perspective from the shared graph alongside its three hypothesis links. Existing cosine vectors, issue co-occurrence and source-record incidence remain retrieval and contextual artifacts. Historical claims awaiting composition require further extraction to complete the semantic migration.

Source identity and exact evidence → extracted or accepted English proposition → qualified Hyperbase statement → account framing → composed perspective → simulation input draft.

The production multilingual cosine embeddings remain the retrieval layer. The semantic layer uses Hyperbase nested hyperedges for composition. English labels and structured metadata live in a registry indexed by content-derived atoms. Typed nesting preserves source support, attribution, event status, negation scope, conditions and time. This avoids embedding raw prose directly into hyperedge syntax.

`semantic_pipeline/nested.py` implements the composition contract and export. The initial input is the 80 versioned owner-accepted readings. Their 13 existing framing families determine the initial composition. Each generated object preserves the constituent statements and source hashes. This is a deterministic generation baseline using curated framing families. Automatic discovery of new framing families and model-generated perspective explanations remain a subsequent implementation step.

## Ownership of each stage

| Stage | Implementation |
|---|---|
| Source identity, scope and evidence | identity.py, sample.py, extraction_schema.py |
| Actual language-model inference | extraction.py, extract.py |
| Spanish parser conversion | hyperbase_converter.py |
| English error inspection | meaning_review.py, bounded_retry.py |
| Accepted prototype interpretations | data/perspective_readings.json |
| Nested Hyperbase composition | nested.py |
| English perspective inspection | Engine room, NLP, Nested perspectives |
| Simulation boundary | scenario() export with explicit empty mechanisms, parameters and initial state |

The simulation consumes a chosen perspective together with its evidence graph and feedback questions. Agent identities, effect sizes and transitions require explicit scenario assumptions. The exported readiness field records that dependency.

## Reproduce

Install Hyperbase in the research environment if needed. The existing local installation supplies `hyperbase.hedge`.

```powershell
python -m semantic_pipeline.nested --output output/nested_semantic_graph.json
python -m pytest tests/test_nested.py -q
python -m streamlit run streamlit_app.py
```

Open Engine room → NLP → Nested perspectives. Select a framing family, expand its account readings, inspect the actual nested hyperedges and registry, then download the semantic graph or simulation input draft.

## Development assumptions and future checks

Source accounts and accepted readings are assumed true for this test prototype. The [validation register](PERSPECTIVE_PROTOTYPE_DIRECTION.md) retains the diagnosed extraction failures and future fidelity, attribution, coverage and simulation checks. Perspective counts describe this development sample. Source passage counts require source/account deduplication before they can describe distinct voices.

The architecture fixes the boundaries and representation. Further extractors can produce the same qualified proposition contract. Further perspective generators can propose compositions while retaining evidence and generated-addition status.
