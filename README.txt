WORK4PROGRESS COLOMBIA   /   IMPACT PORTFOLIO
14 December 2026   |   Internal research prototype   |   Arthur Mitchell Amalir

RUN THE PLATFORM

1. Extract the whole ZIP to a short, writable folder. Do not run it inside
   the ZIP. Keep the folder structure intact.
2. Install 64-bit Python 3.12 from https://www.python.org/downloads/ if
   needed. Use a computer where you can install Python packages.
3. Open a terminal in the Work4Progress folder that contains start.py.
   On Windows, right-click the folder background and choose Open in Terminal.

   Windows PowerShell       py -3.12 start.py
   macOS or Linux           python3.12 start.py

   The first launch creates .venv and installs requirements.txt from PyPI.
   Allow several minutes and keep the terminal open. Later launches reuse
   the environment. No API keys, Streamlit account or GPU are required.
4. The launcher opens the browser. If it does not, copy the local address
   printed in the terminal. Press Ctrl+C in that terminal to stop.
   Rerun the same command to reopen. On Linux, install the Python 3.12 venv
   package if the system reports that ensurepip is missing.

FIRST VISIT

Choose Open Necoclí across all themes. Overview shows documented activity.
Mapping lets you browse territories, initiatives and linked organisations.
In Listening, search the Spanish accounts for precios. Compare the accounts
with provisional English interpretations in Sensemaking. Follow sources.
The optional planning question is a note. Territory and theme filter the
records. Fixed studies and simulations have their own scope and assumptions.

Open Worked examples to compare care and employment options, design a
tourism pilot, stress-test eight packages or update a Bayesian allocation.
In Bayesian allocation, change the uncertainty from 1 to 5 and observe the
funding mix. Finance & Portfolio contains the detailed calculations.
Engine room includes the underlying research pages and unresolved audits.
Read docs/PORTFOLIO_PREVIEW.md for a longer walkthrough.

DATA AND LIMITS

This is a local application snapshot with Python source, reduced programme
records, extracted document text, saved analyses and model inputs. Only
share with colleagues authorised to review the underlying material.
The text can contain identifying context. Do not publish or redistribute.
No original PDF archive, private credentials, personal name key, raw Sisbén
microdata, model training environment or complete development repository.
The Sisbén comparison uses grouped counts and weights. Procurement data
is limited to counts and term matches. Neural views use saved results.
The optional extended territorial monitoring table is supplied by the user.

Satellite, Terrain and Streets fetch online map tiles. No tiles skips the
basemap. Terrain is a topographic view. Points represent whole territories.
Some interactive network resources and external references need internet.
The app runs on this computer. Research actions can save files locally.
Use the download buttons to keep notes before ending the browser session.

Listening is a purposive sample. Scenario effects, costs and Bayesian views
are assumptions. The model comparisons do not establish programme impact.
KPI validation and model leakage warnings are existing research findings.
Some Engine room references describe original development paths and files.
A developer can also run python -m streamlit run streamlit_app.py
--server.address 127.0.0.1 in an environment with requirements.txt installed.
