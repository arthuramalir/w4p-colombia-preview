# Structured extraction comparison

All interpretations are drafts. No accuracy score has been computed from these outputs.

| Method | Actual execution | Interpretation |
|---|---|---|
| lexical_claim_baseline | completed_deterministic_draft | Lexical facet cues and copied legacy labels; unknown attribution and relations abstain. Machine labels are not gold. |
| hyperbase_alphabeta | completed_local_experiment | Raw Spanish semantic hypergraphs retained for bilingual review; no domain-frame conversion asserted. |
| langextract | unavailable_not_installed | No local LangExtract provider/model was configured. No cloud requests or credentials used. |

## Actual run

- Deterministic draft frames: 80; schema or declared-source failures: 0.
- Unresolved source identities retained as difficult examples: 2; these are not promoted to verified evidence.
- Hyperbase passages attempted: 8; sentence parses: 8; parser-flagged failures: 0.
- Hyperbase sentence parses aligned to their source passages: 8.
- Independently reviewed semantic accuracy: not computed.

The deterministic baseline emits schema-valid candidate facets linked to cue spans. It preserves unknowns; it does not identify a speaker or infer social relationships from topic overlap.

Hyperbase, when available, is tested on development passages only. Its raw edge, tokens, parser failure flags and source alignment are saved in hyperbase_parses.jsonl. A successful parse is a structural result, not proof of semantic accuracy.

LangExtract can be evaluated later with an explicitly configured local provider. An absent package or unconfigured provider remains an honest not-run result.

## Questions for independent bilingual review

- Who is reporting, and whom is the statement about?
- Are negation and its scope retained?
- Is the response proposed or performed?
- Are conditions, time and unspecified actors retained?
- Does any relation add information unsupported by the passage?
