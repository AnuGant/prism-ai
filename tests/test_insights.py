import pytest

import config
from agents import insights as insights_module
from agents import load_sample_state
from agents.insights import (
    InsightModel,
    InsightsResponse,
    generate_insights,
    validate_insights,
)

SETTINGS_KEYS = ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL", "TAVILY_API_KEY")


@pytest.fixture(autouse=True)
def no_credentials(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key in SETTINGS_KEYS:
        monkeypatch.delenv(key, raising=False)


def _state():
    state = load_sample_state()
    state["insights"] = []
    state["execution_log"] = ["research", "verify"]
    return state


def test_offline_fallback_uses_supported_claims():
    state = _state()
    update = generate_insights(state)

    assert update["insights"] == [
        {"finding": "Northstar supports audit log export.", "source_ids": ["S1"]}
    ]
    assert update["execution_log"] == ["research", "verify", "insights"]
    assert "errors" not in update
    assert state["insights"] == []  # input state untouched


def test_offline_fallback_with_no_supported_claims_is_empty():
    state = _state()
    state["verified_claims"] = [c for c in state["verified_claims"] if c["status"] != "supported"]
    assert generate_insights(state)["insights"] == []


def test_all_insight_citations_exist_in_sources():
    state = _state()
    known = {s["source_id"] for s in state["sources"]}
    for insight in generate_insights(state)["insights"]:
        assert insight["source_ids"]
        assert set(insight["source_ids"]) <= known


def test_validate_rejects_invalid_source_ids():
    sources = load_sample_state()["sources"]
    raw = [
        {"finding": "Mixed citations.", "source_ids": ["S1", "S9"]},
        {"finding": "Only invented citations.", "source_ids": ["S42"]},
    ]
    valid, errors = validate_insights(raw, sources)

    assert valid == [{"finding": "Mixed citations.", "source_ids": ["S1"]}]
    assert any("S9" in e for e in errors)
    assert any("dropped uncited insight: Only invented citations." in e for e in errors)


def test_llm_path_output_is_validated(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    fake = InsightsResponse(insights=[
        InsightModel(finding="Northstar fits both criteria.", source_ids=["S1", "S3"]),
        InsightModel(finding="Invented.", source_ids=["S7"]),
    ])
    monkeypatch.setattr(
        insights_module, "_llm_insights",
        lambda state, settings: [i.model_dump() for i in fake.insights],
    )
    state = _state()
    update = generate_insights(state)

    assert update["insights"] == [
        {"finding": "Northstar fits both criteria.", "source_ids": ["S1", "S3"]}
    ]
    assert update["errors"] and "S7" in update["errors"][0]


def test_llm_failure_falls_back_offline(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")

    def boom(state, settings):
        raise RuntimeError("provider down")

    monkeypatch.setattr(insights_module, "_llm_insights", boom)
    update = generate_insights(_state())

    assert update["insights"] == [
        {"finding": "Northstar supports audit log export.", "source_ids": ["S1"]}
    ]
    assert "LLM call failed" in update["errors"][0]
