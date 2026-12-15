# Work4Progress Colombia — hosted preview

Streamlit deployment repository for the Work4Progress Colombia impact-portfolio
prototype. The entry point is `streamlit_app.py`.

This repository is private and the deployed app is intended for invited viewers
only. It contains source code and qualitative programme material. Do not make it
public.

## Local run

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m streamlit run streamlit_app.py
```

`start.py` does the same on Windows, macOS and Linux: `python start.py`.

## Notes for hosted use

- The filesystem on a hosted instance is ephemeral. Anything saved by the
  parameter register or research actions is lost when the app restarts.
- Map backgrounds (Satellite, Terrain, Streets) need outbound internet access.
- No API keys or credentials are required.
