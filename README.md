# PRISM AI

PRISM AI is a multi-agent research and decision intelligence assistant. Its first demonstration evaluates enterprise AI platforms against a team's requirements.

The current foundation runs four LangGraph agents with synthetic evidence in a minimal Streamlit interface. Every question receives the same demonstration evidence. Live Tavily and model calls are the next implementation milestone.

## Start locally

Use Python 3.12, the version verified for this foundation.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`. Run `python -m pytest -q` to test the foundation. The demo needs no API keys.

See the [developer handoff](handoff.md), [shared contract](contract.md), and [requirements](requirements.md).
