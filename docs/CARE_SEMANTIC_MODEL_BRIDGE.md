# Care idea graph and model-view register

Implemented in the existing `streamlit_app.py` care example, route `/investment-example`.

## Presentation flow

1. Open the graph and select a perspective or mechanism. Inspection leaves model settings alone.
2. Press **Use this explanation in the comparison** to apply the selected hypothesis.
3. Read the nine-row comparison across three explanations and three responses. Delivery, costs and missing follow-up settings are shared. The active explanation and its feedback question appear above the existing decision workflow.
4. Use Compare options to adjust assumptions. Save a response through Decision record. The saved record contains the active semantic register and the complete competing-mechanism comparison.

The presentation explains the assumed differences directly. The care hypothesis gives the combined response a larger employment multiplier. Coordination gives both support responses the same multiplier. The market hypothesis sets additional employment to zero while participation can still change. This supports examining tradeoffs without an automatic preference rule.

`semantic_pipeline/care_comparison.py` provides the reproducible comparison used in both the presentation and saved record. `tests/test_care_presentation.py` checks shared settings, model equality and the browse/apply interaction.

The page opens with a hierarchical graph. Broad issues are large nodes. Perspective, mechanism and response nodes are smaller. Claims, model views and source references appear at deeper detail settings. Selecting a node exposes its fields and incoming/outgoing typed relationships. A select box provides the same inspection path as graph selection.

The bounded case uses Care & participation, Access & coordination, and Livelihoods & markets. These labels organise this case. The graph does not add climate findings absent from its selected evidence.

`semantic_pipeline/care_bridge.py` builds the register from the actual care hypotheses, options and documentary evidence. Four documentary claims carry source text, SHA-256, PDF page and record references. Recorded account 15 supplies contextual support for alternative explanations, with its unknown connection to the care participants retained.

Nine model views cover the three hypotheses crossed with three response alternatives. Each view records the exact access increment and employment multiplier consumed by the existing care model, units, population, horizon, assumption basis, shared evidence dependency and revision question. Numerical assumptions are obtained directly from `HYPOTHESES` and `option_parameters`. The register does not perform a Gaussian or Bayesian update.

The graph export includes the active configuration and a content-derived snapshot identifier. Care decision records also embed the register, linking the saved interpretation and numerical comparison. Existing decisions retain their historical schema and can be read without this optional addition.

Validation uses `python -m pytest tests/test_care_bridge.py tools/test_care_governance.py -q`. Tests check graph references, deterministic snapshots, numerical equality with the running model, page navigation, node inspection and the existing save/review flow.

Perspectives and mechanisms are explicit working case interpretations. The graph supplies an inspectable bridge toward broader automatic perspective generation. Costs, synthetic employment counts and opinion response coefficients retain their existing scenario basis.
