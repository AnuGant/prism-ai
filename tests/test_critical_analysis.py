import json
from unittest.mock import patch

from agents import load_sample_state
from agents.verify import AnalysisOutput, verify
from state import initial_state


def test_verify_checks_citations_and_passes_evidence(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    state = load_sample_state()
    response = AnalysisOutput.model_validate({
        "verified_claims": [
            *state["verified_claims"],
            {"claim": "Unknown source", "source_ids": ["S99"], "status": "supported"},
            {"claim": "Missing citation", "source_ids": [], "status": "contradicted"},
        ],
        "contradictions": state["contradictions"],
        "research_gaps": state["research_gaps"],
    })
    with patch("agents.verify.ChatOpenAI") as model:
        structured = model.return_value.with_structured_output
        structured.return_value.invoke.return_value = response
        result = verify(state)

    structured.assert_called_once_with(AnalysisOutput, method="json_schema", strict=True)
    messages = structured.return_value.invoke.call_args.args[0]
    payload = json.loads(messages[1][1])
    assert payload["question"] == state["question"]
    assert [source["source_id"] for source in payload["sources"]] == ["S1", "S2", "S3"]
    assert result["verified_claims"] == state["verified_claims"]
    assert result["contradictions"] == state["contradictions"]
    assert result["research_gaps"] == state["research_gaps"]
    assert result["execution_log"] == [*state["execution_log"], "verify"]
    assert result["errors"] == ["Discarded claims with missing text or invalid citations."]


def test_verify_skips_model_when_sources_are_missing():
    with patch("agents.verify.ChatOpenAI") as model:
        result = verify(initial_state("Which platform should we pilot?"))
    model.assert_not_called()
    assert result["verified_claims"] == []
    assert result["research_gaps"] == ["No sources were available to verify claims."]


def test_verify_reports_missing_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with patch("agents.verify.ChatOpenAI") as model:
        result = verify(load_sample_state())
    model.assert_not_called()
    assert result["errors"] == ["Set OPENAI_API_KEY to verify claims."]


def test_verify_handles_missing_structured_response(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    with patch("agents.verify.ChatOpenAI") as model:
        model.return_value.with_structured_output.return_value.invoke.return_value = None
        result = verify(load_sample_state())
    assert result["verified_claims"] == []
    assert result["errors"] == ["Claim verification failed. Check the model and API settings."]
