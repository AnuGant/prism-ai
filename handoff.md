# Developer B handoff

Start with [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), and [contract.md](contract.md). Use [fixtures/sample_state.json](fixtures/sample_state.json) to build the UI and agents independently. It contains synthetic web evidence, claims in all three statuses, insights, gaps, and a cited report.

## Files and entry points

- `state.py` defines `ResearchState`, `StateUpdate`, and `initial_state(question: str) -> ResearchState`.
- `graph.py` exposes `run_research(question: str) -> dict`.
- `agents/research.py` exposes `research(state: ResearchState) -> StateUpdate`.
- `agents/verify.py` exposes `verify(state: ResearchState) -> StateUpdate`.
- `agents/insights.py` exposes `generate_insights(state: ResearchState) -> StateUpdate`.
- `agents/report.py` exposes `build_report(state: ResearchState) -> StateUpdate`.
- `app.py` is the Streamlit entry point. `config.py` exposes `load_settings() -> Settings`.
- `tests/test_skeleton.py` checks the fixture, graph, and UI.

State carries the original question, queries, sources, claims, contradictions, gaps, insights, Markdown report, research round, follow-up queries, logs, and errors. Use the source list to resolve citations such as `[S1]` and preserve stable IDs. Source records already support nullable document metadata.

## Install and run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'from graph import run_research; print(run_research("Which platform should we pilot?")["report"])'
python -m streamlit run app.py
python -m pytest -q
```

See the [README](README.md) for Windows activation. The skeleton requires no API credentials. For future live integration, copy `.env.example` to `.env` and fill in the provider settings. Leave `OPENAI_BASE_URL` empty to use the OpenAI client default, or set it to the chosen OpenAI-compatible endpoint. The loader exposes an empty URL as `None`; omit the base URL argument when initializing the future client. Keep real keys out of Git and use deployment secrets for hosted runs.

## Ownership and limitations

Developer A owns the foundation, graph, retrieval, critical analysis, backend integration, and optional traditional and agentic RAG. Developer B owns insights, report generation, Streamlit, citation rendering, optional PDF upload UI, deployment, and README and demo preparation. See [tasks.md](tasks.md) for order and dependencies.

The graph returns fixed synthetic evidence for every input. Live providers, citation rendering, PDF ingestion, and follow-up routing are future work. OpenRouter structured outputs and embeddings are unverified. There is no credential dependency for Developer B's fixture-based work.

Agree together before changing the shared contract, public signatures, citation syntax, routing, ownership, or selecting the demo provider and model. Merge into main only with the project owner's approval.

## Foundation verification

Verified on Python 3.12.14. Dependency installation and `python -m pip check` succeeded. The six offline tests passed, including a Streamlit form submission. The command-line smoke test returned the cited synthetic report with all provider variables unset. Git ignored `.env`, `.env.local`, `.env.production`, and `.streamlit/secrets.toml`, and allowed `.env.example`.
