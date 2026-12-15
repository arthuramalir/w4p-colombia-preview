# Recovery test results (synthetic instrument rehearsal)

- seed: 20261021 | tables: trust_survey, trust_panel, attendance_panel, forms_audit, learning_roster, adoption_records
- tag: `synthetic_instrument` - results validate INSTRUMENTS, never calibrate parameters.
- iteration history: v1 (trust_survey) could not recover the per-session gain -
  the 5-point battery saturates at realistic exposure (~10 sessions) and the
  naive per-person estimator deflates a fixed bias. Instrument v2 (trust_panel,
  early adjacent waves, pre-declared headroom rule, tol 0.05 declared BEFORE
  its first run) was added; v1 tables were regenerated on a separate RNG
  stream and stayed byte-identical - no v1 verdict was changed afterwards.
  v3 adds a censored-ordinal ITEM model on the same v2 panel (thresholds
  0.3/0.5/0.7/0.9 from the battery's declared scoring rule; tol 0.04 and the
  estimator spec declared BEFORE its first run): it recovers the gain
  (0.143 vs 0.15) AND separates the social-desirability bias (0.060 vs 0.07).

| parameter | truth | estimate | tol | verdict | note |
|---|---|---|---|---|---|
| trust_necocli | 0.45 | 0.45 | 0.05 | **recovered** |  |
| trust_bogota | 0.3 | 0.3 | 0.05 | **recovered** |  |
| trust_cartagena | 0.55 | 0.55 | 0.05 | **recovered** |  |
| trust_gain_per_session | 0.15 | 0.0504 | 0.05 | **partial** | raw post inflated +0.07 (social desirability); dividing by n_session deflates fixed bias AND the battery saturates at realistic exposure (~10 sessions) - superseded by trust_gain_waves (v2) |
| trust_gain_waves | 0.15 | 0.0848 | 0.05 | **partial** | diff 0.065 > tol 0.05 |
| trust_gain_ordinal | 0.15 | 0.143 | 0.04 | **recovered** |  |
| bias_ordinal | 0.07 | 0.0598 | 0.05 | **recovered** |  |
| fatigue_breakpoint | 4 | 4.0 | 1.0 | **recovered** |  |
| referral_share | 0.5914 | 0.6015 | 0.08 | **recovered** |  |
| crowding_out_g | -0.2 | -0.1781 | 0.08 | **recovered** |  |
| recording_cost | 0.5 | 0.5174 | 0.015 | **partial** | diff 0.017 > tol 0.015 |
| density_thematic | 0.35 | 0.3688 | 0.08 | **recovered** |  |
| density_infrastructure | 0.25 | 0.2333 | 0.08 | **recovered** |  |
| density_institutional | 0.15 | 0.1729 | 0.08 | **recovered** |  |
| density_funding | 0.12 | 0.1104 | 0.08 | **recovered** |  |
| funding_hub_share | 0.7 | 0.7925 | 0.08 | **partial** | diff 0.092 > tol 0.08 |
| adoption_rate | 0.18 | 0.1667 | 0.06 | **recovered** |  |

## Negative control: L1 direction (participation <-> trust)

- r(attendance -> trust change), naive        = -0.303
- r(attendance -> trust change), sub-ceiling  = n/a - only 2 sub-ceiling responses in the v1 design
- r(pre-trust -> attendance)                  = 0.340
- verdict: **not identifiable by design**

The naive sign is an artifact: the 5-point battery saturates for high-exposure
respondents, so the v1 survey alone would tell the funder attendance HURTS
trust. v2 (trust_panel) fixes the GAIN estimate; it does not fix direction -
that needs 3+ trust waves spanning a full quarter, or randomized invitation
order - priced in FIELD_INSTRUMENTS.md.
