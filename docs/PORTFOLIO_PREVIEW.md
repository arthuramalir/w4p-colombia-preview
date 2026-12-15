# Work4Progress impact portfolio

Run the dashboard from the project directory with `python -m streamlit run streamlit_app.py`.
The earlier `test_streamlit_app.py` command launches the same application for compatibility.

The dashboard keeps the original routes under Engine room. The original modules have their own controls and record stores. Use Back to impact portfolio on original pages to return to the dashboard. The dashboard retains working selections within a Streamlit session. Download a draft before refreshing or closing the tab.

## Start with a brief

Choose a territory to open **Overview**. A thematic area and planning question are optional.
The question is carried into notes and drafts. It does not filter records or set the simulation objective. Use **Mapping** for actors and networks, **Listening**
for accounts and population coverage, and **Sensemaking** to trace interpretations
back to sources. **Finance & Portfolio** provides the allocation and evaluation tools.
**Worked examples** opens a library of four guided applications. The **Engine room** retains the
original research pages, technical checks and experiments.

## Exploring a territory

1. Choose Necoclí with all themes. In **Overview**, inspect the quarterly record counts, source dates and latest activity. Territorial indicators shows five published comparisons and accepts an optional observations table.
2. Open **Mapping → Actors**. Select an organisation or initiative, review its records and trace the actor into Sensemaking. Geography follows the filters and includes territories tagged on the same records. Structural diagnostics use the programme snapshot.
3. In **Listening → Accounts**, narrow the records by age, occupation, gender or text. Select **Connect this account to Mapping** to inspect its recorded relationships and potential thematic links in Sensemaking.
4. Use **Sensemaking → Perspectives** to examine the fixed 80-passage sample. Inspect the original source and the separate saved model output. Use **Hypotheses** to compare two explanations, cite claims and export discussion notes.
5. Open **Finance & Portfolio**. Interventions, Costs & flows and Allocation share the budget, package selection and cost and outcome cases. Scenarios has its own ceiling and scenario selection. Bayesian views compares three alternatives. Sensitivity uses a different four-option model.
6. In a worked example or Finance & Portfolio, open **Evaluation & learning** and record a question. Return to Overview to investigate the question within this session.

Record filters apply to the scoped exploration views. Fixed snapshots and simulations identify their own population or source coverage. The selected brief does not recalibrate the models.

## Worked examples

**Portfolio stress test** uses eight synthetic packages. Adjust the ceiling and scenarios, then compare a feasible mix with each scenario's own best choice. The shortfall is expressed in additional paid-work transitions at 12 months.

1. **Care & access** — Open Mapping & Listening. Inspect the market explanation and apply it. The existing market scenario sets additional paid work to zero while participation can still change. Adjust the grant ceiling in Compare options. Only affordable choices can enter a new draft. Apply assumptions to commit simulation settings. The ACAMCOPAZ pricing exercise is independent of the model allowances. The worked follow-up belongs to the care-support example only.
2. **Tourism** — Choose the bookings or paid-role pilot. Inspect the original plan references, programme records, regional context and contrasting accounts. Review the pilot-specific continuation criteria. The two illustrative budgets are separate from historical prices. No employment effects are calculated for tourism.
3. **Bayesian allocation** — Keep the synthetic COP 36M budget and the care view of seven additional outcomes. Move its standard deviation from 1 to 5. The leading mix changes from training with care plus market linkage to training plus enterprise support. Switch the view off to restore the initial calculation. The view is hypothetical and independent of the care pilot. The comparison holds updated beliefs fixed when valuing reallocation. Three groups of 60 are distinct from the care and eight-package examples.

## Research

Engine room → All modules includes the original pages. Open questions & missing inputs groups the outstanding measurement, pricing, interpretation, modelling and governance tasks with downloadable method notes. Technical experiments and original save workflows remain available there.

Run the dashboard checks with `python -m pytest tests/test_portfolio_preview.py tests/test_preview_workspaces.py -q`.


### Presenting the dashboard

Open **Necoclí across all themes** for a direct introduction. In **Overview**, compare the territory map with the record counts. Use **Explore map layers** to browse shared territory tags and open a record. **Map listening sessions** in Listening opens that same map using the study filters, independent of account text and demographics.

To hide the Engine room tab for a presentation, set `$env:W4P_PRESENTATION = "1"` in PowerShell before starting Streamlit. Remove the variable with `Remove-Item Env:W4P_PRESENTATION` and restart for the full navigation. This only changes the menu. Research URLs remain registered. Review permissions, raw text, downloads and write actions before any external hosting.
