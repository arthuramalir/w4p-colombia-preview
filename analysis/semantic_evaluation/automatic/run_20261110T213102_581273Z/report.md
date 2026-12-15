# Automatic extraction: execution and coverage

Run: `run_20261110T213102_581273Z`. Status: **completed_with_failures**.

These are actual generated draft outputs. Counts and source matching do not measure interpretation accuracy.

| Method | Saved passage results | Passages with output | Propositions / cues | Status counts |
|---|---:|---:|---:|---|
| llm | 80 | 63 | 81 | {'completed': 62, 'failed': 17, 'partial': 1} |
| hyperbase | 80 | 16 | 40 | {'partial': 16, 'failed': 64} |
| lexical | 80 | 52 | 145 | {'partial': 80} |

## llm: candidate groups

8 automatically formed groups; labels are representative member readings.

- Business lacks working capital [reported_state] — 9 propositions/cues, 6 passages, 6 distinct source units.
- Entrepreneur may not have formal map [reported_action] — 7 propositions/cues, 6 passages, 5 distinct source units.
- Farmers want to acquire technical tools [proposed] — 6 propositions/cues, 4 passages, 4 distinct source units.
- Fundación prioritizes improvement of drainage and canals [reported_action] — 16 propositions/cues, 15 passages, 13 distinct source units.
- Necoclí involved participants [reported_action] — 20 propositions/cues, 16 passages, 13 distinct source units.
- Project requires training [proposed] — 8 propositions/cues, 7 passages, 7 distinct source units.
- Tourism promotes local businesses [reported_action] — 7 propositions/cues, 6 passages, 6 distinct source units.
- Vitrina digital contributes to economic development [reported_action] — 8 propositions/cues, 7 passages, 7 distinct source units.

## hyperbase: candidate groups

1 automatically formed groups; labels are representative member readings.

- NECOCLÍ — has — MAGIA. [reported_state] — 1 propositions/cues, 1 passages, 1 distinct source units.

## lexical: candidate groups

8 automatically formed groups; labels are representative member readings.

- Lexical mention of Necocli; relation and stance unspecified. [unknown] — 9 propositions/cues, 9 passages, 9 distinct source units.
- Lexical mention of agriculture; relation and stance unspecified. [unknown] — 10 propositions/cues, 9 passages, 7 distinct source units.
- Lexical mention of commerce; relation and stance unspecified. [unknown] — 17 propositions/cues, 13 passages, 13 distinct source units.
- Lexical mention of knowledge; relation and stance unspecified. [unknown] — 11 propositions/cues, 10 passages, 8 distinct source units.
- Lexical mention of participation; relation and stance unspecified. [unknown] — 11 propositions/cues, 6 passages, 5 distinct source units.
- Lexical mention of tourism; relation and stance unspecified. [unknown] — 66 propositions/cues, 37 passages, 31 distinct source units.
- Lexical mention of training; relation and stance unspecified. [unknown] — 14 propositions/cues, 12 passages, 8 distinct source units.
- Lexical mention of youth; relation and stance unspecified. [unknown] — 7 propositions/cues, 7 passages, 7 distinct source units.

## Reading rules

- Lexical outputs are cue mentions, not extracted semantic relations.
- Hyperbase partial output has bounded English translation and sentence-level evidence; a failed conversion can mean an unsupported construction rather than a parser execution error.
- LLM quotations may match exactly or uniquely after whitespace normalisation. Stored text and offsets always reference the exact original source.
- Rejected quotations, unknown fields and extraction failures remain in the method result files. A missing output does not establish that a phenomenon is absent.
- Assistant annotations were not supplied as model answers or group labels. They are development references rather than independent gold.
- Automatic groups are geometric candidates, not measured agreement, conflict, causal effects or validated wickedness scores.
- This sample is now development material; subsequent accuracy assessment needs a fresh source group.
