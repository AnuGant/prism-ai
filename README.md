# PRISM AI

PRISM AI is a multi-agent deep researcher. You ask a question, it searches the web with Tavily, checks which claims the evidence supports, contradicts or leaves unverified, turns that into decision-relevant insights, and writes a Markdown report whose key statements are cited with [S1]-style IDs that link to the source list, and any citation that doesn't match a source is removed. The Streamlit app shows the report, the source evidence, and each agent's output so you can see how the answer was built.

- **Live demo:** https://prism-ai-5v6eexeeecfuurtxjcutqp.streamlit.app/
- **Demo video:** https://github.com/AnuGant/prism-ai/releases/tag/demo-v1

## How it works

Four agents run in a fixed order in a [LangGraph](https://langchain-ai.github.io/langgraph/) `StateGraph`. They share one `ResearchState` ([state.py](state.py)). Each agent reads the state and returns only the fields it owns. The shared contract is in [contract.md](contract.md).

```mermaid
flowchart LR
    Q([Question]) --> R
    R["1. Research<br/>Tavily web search<br/>→ search_queries, sources S1..Sn"] --> V
    V["2. Verification<br/>critical analysis (LLM)<br/>→ verified_claims, contradictions, research_gaps"] --> I
    I["3. Insight generation<br/>(LLM)<br/>→ insights"] --> B
    B["4. Report builder<br/>(LLM + fixed sections)<br/>→ report"] --> UI([Streamlit app])
```

| # | Agent | Module | What it does |
|---|---|---|---|
| 1 | Research | [agents/research.py](agents/research.py) | Runs one Tavily search for the question (up to 5 results). Keeps results with an http(s) URL and content, skips duplicate URLs, and assigns source IDs `S1`, `S2`, … in order. |
| 2 | Verification | [agents/verify.py](agents/verify.py) | Asks the LLM, with structured output, to extract claims from the source excerpts and mark each one `supported`, `contradicted` or `unverified`. It also records contradictions and research gaps. |
| 3 | Insight generation | [agents/insights.py](agents/insights.py) | Turns the claims, contradictions and gaps into 3–5 cited findings (Pydantic structured output). |
| 4 | Report builder | [agents/report.py](agents/report.py) | The LLM writes the executive summary, key findings and up to three research next steps. The code builds the evidence sections (Supported / Contradicted / Could not verify) and the Sources list directly from the state. |

**Live vs. demo mode.** [graph.py](graph.py) runs the live graph when `TAVILY_API_KEY` or `OPENAI_API_KEY` is set. With neither set, Research and Verification return the synthetic example in [fixtures/sample_state.json](fixtures/sample_state.json), and Insights and Report use their offline versions. The app then labels the results as synthetic evidence. If the LLM call fails in Insights or Report, they fall back to a deterministic offline version and add a note to `errors`.

## Trust and citation safeguards

- **Claim status.** Every claim is `supported`, `contradicted` or `unverified`. Supported and contradicted claims must cite at least one source; the verifier discards claims that don't, or that cite unknown IDs, and logs it in `errors`.
- **Citations must match a source.** Source IDs are assigned by the code, not the model. Insights with unknown source IDs have those IDs removed (and are dropped if none remain). In the report, every `[S#]` that isn't in `sources` is removed. Both are recorded in `errors`.
- **Evidence only.** The prompts tell each model to use only the supplied sources and claims and to treat source text as evidence, not instructions. The report's claim sections and source list are built from the state, so the model cannot rewrite them.
- **Visible problems.** The app shows any `errors` in a warning box above the report and in the "Agent outputs" section.

## Tech stack

- Python
- LangGraph (agent orchestration) and LangChain / `langchain-openai` (model calls, structured output)
- OpenAI `gpt-4.1-mini` (default when `OPENAI_MODEL` is empty)
- Tavily (web search)
- Streamlit (UI)
- Pydantic (structured LLM output), pytest and jsonschema (tests)

## Setup and run

Python 3.12 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1`.

Fill in `.env` (it is git-ignored; never commit it):

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Key for the LLM (Verification, Insights, Report) |
| `OPENAI_MODEL` | Optional. Defaults to `gpt-4.1-mini` |
| `OPENAI_BASE_URL` | Optional. Leave empty for the OpenAI default, or set an OpenAI-compatible endpoint |
| `TAVILY_API_KEY` | Key for Tavily web search |

Leave both keys empty to run the demo mode on synthetic data.

Run the app:

```bash
python -m streamlit run app.py
```

Run the tests. They run offline with no keys needed: Tavily and LLM calls are mocked.

```bash
python -m pytest -q
```

## Project structure

| Path | Role |
|---|---|
| [app.py](app.py) | Streamlit UI: question box, status line, cited report, "Source evidence" and "Agent outputs" panels |
| [graph.py](graph.py) | Builds the LangGraph pipeline; `run_research(question)` returns the final state |
| [state.py](state.py) | `ResearchState` and `initial_state(question)` |
| [config.py](config.py) | `load_settings()` reads the environment variables (and `.env`) |
| [agents/research.py](agents/research.py) | Research agent (Tavily) and its demo version |
| [agents/verify.py](agents/verify.py) | Verification / critical analysis agent and its demo version |
| [agents/insights.py](agents/insights.py) | Insight generation, offline fallback, citation validation |
| [agents/report.py](agents/report.py) | Report builder, offline fallback, citation validation |
| [agents/\_\_init\_\_.py](agents/__init__.py) | `load_sample_state()` for the synthetic fixture |
| [fixtures/sample_state.json](fixtures/sample_state.json) | Synthetic example state used by demo mode and tests |
| [contract.md](contract.md) | Shared state contract and JSON Schema |
| [tests/](tests/) | Offline tests for the contract, graph, each agent and the UI |

## Deployment

Deploy to Streamlit Community Cloud with `app.py` as the entry point and `requirements.txt` for dependencies. Add the keys in the app's **Settings → Secrets** as top-level entries, for example:

```toml
OPENAI_API_KEY = "..."
TAVILY_API_KEY = "..."
OPENAI_MODEL = "gpt-4.1-mini"
```

Streamlit exposes top-level secrets as environment variables, which is what `config.py` reads. Never commit keys: `.env`, `.env.*` (except `.env.example`) and `.streamlit/secrets.toml` are git-ignored.

## Known limitations and future work

- **No PDF upload or RAG.** Only web sources are used. PDF upload and traditional or agentic RAG over documents are not implemented, although the source format already allows document sources.
- **No source quality filtering.** Search results are not ranked or filtered by reliability; any result with a URL and content is used.
- **One search pass.** Research runs a single Tavily query of the question; there is no follow-up search for gaps yet.
- **Results vary between runs.** Search results and LLM output can change, so the claims, insights and report may differ for the same question.
- **Verification needs an LLM key.** Without `OPENAI_API_KEY`, live runs return sources but no verified claims.

## Team

- **Anusha** — backend and orchestration: shared state and contract, LangGraph pipeline, Tavily research, verification
- **Mutsumi** — insight generation, report builder and the Streamlit UI
