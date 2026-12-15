# Streamlit app guide

**Entry point:** `streamlit_app.py`
**Updated:** 14 December 2026

## Impact portfolio and Engine room

Choose a territory to open **Overview**. A thematic area and planning question are optional.
The question is carried into notes and drafts. It does not filter records or set the simulation objective. Use **Mapping** for actors and networks, **Listening**
for accounts and population coverage, and **Sensemaking** to trace interpretations
back to sources. **Finance & Portfolio** provides the allocation and evaluation tools.
**Worked examples** opens a library of four guided applications. The **Engine room** retains the
original research pages, technical checks and experiments.

See the [case walkthrough](docs/PORTFOLIO_PREVIEW.md).
The Engine room at `/research` includes the original modules listed below,
the former Home page at `/home`, research notes and missing inputs.
The technical appendix retains its `/engine-room` address. Research pages
retain their own settings and the study scope controls in the sidebar.

Run from the project root:

```powershell
python -m streamlit run streamlit_app.py
```

The app reads local snapshots and saved artifacts. Opening it does not refresh
the API, train a model, run the wind-tunnel engine, or turn synthetic values
into observations.

## Existing governance modules

| Page | What it shows | Main limit |
|---|---|---|
| **Home** | Governance brief with a current question, evidence gaps, source/model changes against saved drafts, review dates, and the existing workflow/cards | Saved drafts and rehearsals are labelled; chronology and file changes do not establish ecosystem or opinion change |
| **Example · Governance cycle** | One care/access case in Necoclí: Mapping + Listening, competing interpretations, three options, local decision drafts, linked review records and a complete worked-cycle download | Documentary passages and organization mentions are source-grounded. Costs, option effects and future follow-up are synthetic. Associations are not confirmed providers; participant interpretation, full costs and follow-up remain open |
| **Ecosystem overview** | Subtabs in reader-question order: D · Zones → E · Readiness & health (each metric explained) → governance, prototype, evaluation, listening and co-creation graphs → full ecosystem map (last — hardest to read). The full map uses a seeded, pinned layout: no physics jiggle between renders | Projected ties are co-appearance in records, not collaboration or impact; the custom graphs each restate their guardrail (goal links are labels, not performance; evaluation fragmentation is a measurement-linkage finding) |
| **What people think** | Two in-page tabs: the 65 perception records against the semantic map (topic bridge, issue emphasis, 65 × 14 record coverage) and against government data — weighted SISBEN IV 2022 Necoclí (sex, age, occupation, zone coverage) plus a visibly separate DANE 2026 general-population frame | Purposive, single-zone listening sample; coverage and balance only — no representativeness, prevalence, response rate, ranking, composite score, network graph or funding claim; SISBEN and DANE are never merged |
| **Network visualization** | Reader-question view selector (governance, prototyping, evaluation, territory, then listening, co-creation and the two legacy scopes) over the saved exports, with a zone co-presence filter | A projected tie is not proof of collaboration, influence, or impact; node size is connectivity, never importance |
| **Structure & story** | One focus (zone, network, issue, claim community) at a time: highlighted position in the projection beside the claims from the same records, with quotes and provenance | Highlights are co-presence and tagged text — no collaboration, impact, or score is computed |
| **Runs inventory** | NN audit, versioned training runs, historical model artifacts, SHAP, and wind-tunnel registry | A run is useful only for the question and data it actually evaluated |
| **Claims & opinion dynamics** | Claim corpus, issue-coupling matrix `K`, `C(α)`, evidence loops, provenance, and exploratory NN diagnostics | `K` describes co-discussion in documents; it does not measure how people influence one another |
| **Employment outcome** | Person-level synthetic baseline/endline cohort, observed aggregate job records, or fixed synthetic 12-month transition scenarios | Observed data are not person-level follow-up; synthetic contrasts are not causal estimates |
| **Financial layer** | Employment-first cost and portfolio view over the synthetic cohort and project-linked ledger | No real cost-effectiveness, ROI, optimal allocation, or funding recommendation |
| **Wind tunnel** | Parameter registry, causal-skeleton records, contracts, and run registry | The world engine is not built; the registered run has zero simulations |
| **Evidence trace** | Follow any causal object down to the quotes behind it (with PDF page and record key), the manual-map roles, and both reviewers' adjudication decisions; includes the full 60-candidate ledger and the context mappings | Verdicts are documentary support, not field validation; quotes are extracted sentences, not verified facts |

The navigation order intentionally puts the network map before the runs
inventory. The Claims & opinion dynamics page also includes the current
documentary-loop view; consult its captions for the difference between textual
coupling and a hypothesized causal loop.

## How to read the employment page

The starting outcome is supported people who were not in paid work at baseline
and are in paid work 12 months later. Check the definition, denominator, and
follow-up completeness. The default dataset is the person-level synthetic
baseline/endline cohort; its missing follow-up outcomes are blank and are never
coded as unemployed. The observed mode reads a normalized table of aggregate
source KPIs despite the word `synthetic` in its filename. The fixed-scenario
mode remains a separate rehearsal dataset. The cohort, ledger and effect
schemas — and the replacement path — are documented in
`docs/EMPLOYMENT_SPINE_DECISION_OBJECT.md`.

## Hypergraph-NN status

The independent five-seed comparison found no stable lift over degree-only
baselines. The newer versioned one-seed run is shown separately. The candidate
list and learned-embedding displays still use the historical full-graph
checkpoint; they are exploratory structural prompts and are not linked to
employment effects or ABM treatment parameters.

## If something looks stale

The app reads saved files from `analysis/`, `hypergraph_nn/`, `financial_layer/`,
and `windtunnel/`. Some pages use Streamlit caching; restart or clear the app
cache after changing an artifact. For the source inventory and next actions,
see [`docs/PROJECT_STATUS_AND_NEXT_STEPS.md`](docs/PROJECT_STATUS_AND_NEXT_STEPS.md).

##ISSUES
##ECOSYSTEM OVERVIEW (/app_pages/ecosystem_brief.md)
1. zones: good
<just under the tiel: say, necloci dominates network, we are thinking of studyign readiness and health per zones>

2. readiness  & health:
-think about mroe relvlant strucutral / stres test studies (maybe 1 per zone?)

3. governance grap - quite clear
4. prortpy graph - very messy: The pipeline view (04_prototyping): prototypes and the goals, themes, networks and territory they are documented against - what the programme is actually building. (think about how this graph should be represtned)

5. Evlauation graph - very uncelar, maybe a not a graph but a different graphic here? remeber, readiability is key.

6. same thing for lsiteing, hard to read - maybe a graph is not best suited? maybe it is - in any case, it is diffcult to read this.

7. I WANT TO ADD A PERCEPTION GRRAPH (similar to app.py in original - analusing how represnative our pecpertions are (tell me how to do this.))

### Presenting the dashboard

Open **Necoclí across all themes** for a direct introduction. In **Overview**, compare the territory map with the record counts. Use **Explore map layers** to browse shared territory tags and open a record. **Map listening sessions** in Listening opens that same map using the study filters, independent of account text and demographics.

To hide the Engine room tab for a presentation, set `$env:W4P_PRESENTATION = "1"` in PowerShell before starting Streamlit. Remove the variable with `Remove-Item Env:W4P_PRESENTATION` and restart for the full navigation. This only changes the menu. Research URLs remain registered. Review permissions, raw text, downloads and write actions before any external hosting.
