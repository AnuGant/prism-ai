import json
import re
from pathlib import Path

import httpx
import pytest
import requests
from jsonschema import Draft202012Validator
from streamlit.testing.v1 import AppTest

import config
from agents import load_sample_state
from graph import run_research


ROOT = Path(__file__).resolve().parents[1]
ORDER = ["research", "verify", "insights", "report"]
SETTINGS_KEYS = ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL", "TAVILY_API_KEY")


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key in SETTINGS_KEYS:
        monkeypatch.delenv(key, raising=False)

    def reject_http(*args, **kwargs):
        pytest.fail("An offline test attempted an HTTP request.")

    monkeypatch.setattr(httpx.Client, "send", reject_http)
    monkeypatch.setattr(requests.Session, "send", reject_http)


def assert_contract(state):
    contract = (ROOT / "contract.md").read_text(encoding="utf-8")
    schema = json.loads(contract.split("```json\n", 1)[1].split("```", 1)[0])
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(state)

    ids = [source["source_id"] for source in state["sources"]]
    assert ids == [f"S{number}" for number in range(1, len(ids) + 1)]
    cited = set(re.findall(r"\[(S\d+)\]", state["report"]))
    assert cited
    assert cited <= set(ids)
    for item in state["verified_claims"] + state["insights"]:
        assert set(item["source_ids"]) <= set(ids)


def test_fixture_matches_contract():
    sample = load_sample_state()
    assert_contract(sample)
    assert len(sample["sources"]) >= 3
    assert {source["source_type"] for source in sample["sources"]} == {"web"}
    assert {claim["status"] for claim in sample["verified_claims"]} == {
        "supported", "contradicted", "unverified"
    }
    assert sample["research_gaps"] and sample["insights"]
    assert sample["execution_log"] == ORDER
    assert "Synthetic demonstration data" in sample["report"]


def test_contract_accepts_document_source():
    sample = load_sample_state()
    sample["sources"].append({
        "source_id": "S4",
        "source_type": "document",
        "title": "Pilot report",
        "url": None,
        "filename": "pilot.pdf",
        "page_number": 2,
        "content": "Pilot terms apply to the EU region.",
    })
    assert_contract(sample)


def test_graph_runs_all_nodes_without_credentials(offline):
    question = "  What AI platform fits this team?  "
    state = run_research(question)

    assert state["question"] == question
    assert state["execution_log"] == ORDER
    assert state["report"]
    assert not state["errors"]
    assert_contract(state)


def test_graph_rejects_blank_question():
    with pytest.raises(ValueError, match="Enter a research question"):
        run_research("  ")


def test_settings_accept_empty_and_custom_base_url(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key in SETTINGS_KEYS:
        monkeypatch.setenv(key, "")

    assert config.load_settings() == config.Settings(None, None, None, None)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
    assert config.load_settings().openai_base_url == "https://openrouter.ai/api/v1"


def test_streamlit_displays_report_without_credentials(offline):
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.text_area[0].set_value("Which enterprise AI platform should we pilot?")
    app.button[0].click().run()

    assert not app.exception
    assert any("[S1]" in block.value for block in app.markdown)
