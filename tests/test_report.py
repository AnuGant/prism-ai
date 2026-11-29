import re

import pytest

import config
from agents import load_sample_state
from agents import report as report_module
from agents.report import ReportResponse, build_report, validate_citations

SETTINGS_KEYS = ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL", "TAVILY_API_KEY")
HEADINGS = [
    "## Executive summary", "## Key findings", "## What the evidence shows",
    "### Supported", "### Contradicted", "### Could not verify",
    "## Gaps and next steps", "## Sources",
]


@pytest.fixture(autouse=True)
def no_credentials(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key in SETTINGS_KEYS:
        monkeypatch.delenv(key, raising=False)


def _state():
    state = load_sample_state()
    state["report"] = ""
    state["execution_log"] = ["research", "verify", "insights"]
    return state


def _use_fake_llm(monkeypatch, response):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.setattr(report_module, "_llm_sections", lambda state, settings: response)


def test_offline_report_structure_and_content():
    state = _state()
    update = build_report(state)
    report = update["report"]

    assert report.startswith(f"# Research report: {state['question']}\n")
    positions = [report.index(h + "\n") for h in HEADINGS]
    assert positions == sorted(positions)
    assert "Northstar supports audit log export. [S1]" in report
    assert "Meridian stores backups in the EU. [S2]" in report
    assert "Northstar includes EU residency in its pilot plan." in report
    assert "Note: Meridian's EU prompt storage does not extend to backups." in report
    assert "Main finding: Northstar meets the two stated technical criteria in the synthetic evidence [S1] [S3]." in report
    assert report.count("Confirm Northstar pilot pricing") == 1
    assert "- Find sources that resolve the conflict: Meridian's EU prompt storage" in report
    assert "- Verify the claim with a primary source: Northstar includes EU residency" in report
    assert "### Conflicting interpretations" not in report  # fixture has a contradicted claim
    assert "- [S1] Synthetic demonstration data — Northstar audit guide — https://example.com/northstar/audit" in report
    assert update["execution_log"] == ["research", "verify", "insights", "report"]
    assert "errors" not in update
    assert state["report"] == ""  # input state untouched
    assert build_report(state)["report"] == report  # deterministic


def test_report_citations_all_exist_in_sources():
    state = _state()
    report = build_report(state)["report"]
    cited = set(re.findall(r"\[(S\d+)\]", report))
    assert cited == {"S1", "S2", "S3"}


def test_validate_citations_removes_invalid_ids():
    sources = load_sample_state()["sources"]
    cleaned, errors = validate_citations("Fact [S1] [S9]. Other [S2, S7].", sources)

    assert cleaned == "Fact [S1]. Other [S2]."
    assert errors == ["report: removed citations to unknown sources ['S7', 'S9']."]


def test_validate_citations_leaves_valid_report_unchanged():
    sources = load_sample_state()["sources"]
    text = "A [S1] and [S3]."
    assert validate_citations(text, sources) == (text, [])


def test_llm_path_with_faked_model(monkeypatch):
    _use_fake_llm(monkeypatch, ReportResponse(
        executive_summary="Pilot Northstar [S1] [S3]; avoid Meridian [S2] [S12].",
        key_findings=["Northstar exports audit logs [S1]."],
        next_steps=["Get residency terms in writing."],
    ))
    update = build_report(_state())
    report = update["report"]

    assert "Pilot Northstar [S1] [S3]; avoid Meridian [S2]." in report
    assert "- Northstar exports audit logs [S1]." in report
    assert "- Get residency terms in writing." in report
    assert "[S12]" not in report
    assert update["errors"] == ["report: removed citations to unknown sources ['S12']."]
    # evidence and sources sections still come from state
    assert "Northstar supports audit log export. [S1]" in report
    assert "## Sources" in report


def test_llm_failure_falls_back_offline(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")

    def boom(state, settings):
        raise RuntimeError("provider down")

    monkeypatch.setattr(report_module, "_llm_sections", boom)
    state = _state()
    update = build_report(state)

    assert update["report"] == report_module.assemble_report(state, report_module.offline_sections(state))
    assert update["errors"] == ["report: LLM call failed (RuntimeError); used offline fallback."]


def _section(report, heading):
    body = report.split(heading + "\n\n", 1)[1]
    return body.split("\n\n#", 1)[0]


def test_contradiction_notes_without_contradicted_claims_get_own_heading():
    state = _state()
    state["verified_claims"] = [c for c in state["verified_claims"] if c["status"] != "contradicted"]
    report = build_report(state)["report"]

    assert _section(report, "### Contradicted") == "- No contradicted claims."
    assert _section(report, "### Conflicting interpretations") == (
        "- Meridian's EU prompt storage does not extend to backups."
    )
    assert report.index("### Contradicted") < report.index("### Conflicting interpretations") < report.index("### Could not verify")


def test_no_conflicting_interpretations_heading_without_notes():
    state = _state()
    state["verified_claims"] = [c for c in state["verified_claims"] if c["status"] != "contradicted"]
    state["contradictions"] = []
    report = build_report(state)["report"]

    assert _section(report, "### Contradicted") == "- No contradicted claims."
    assert "Conflicting interpretations" not in report


def test_next_steps_capped_at_three(monkeypatch):
    _use_fake_llm(monkeypatch, ReportResponse(
        executive_summary="Summary [S1].",
        key_findings=["Finding [S1]."],
        next_steps=[f"Search step {n}" for n in range(1, 6)],
    ))
    report = build_report(_state())["report"]

    assert "Search step 3" in report and "Search step 4" not in report


def test_offline_next_steps_capped_at_three():
    state = _state()
    state["contradictions"] = [f"Conflict {n}." for n in range(1, 6)]
    steps = report_module.offline_sections(state).next_steps
    assert len(steps) == 3
    assert all(step.startswith("Find sources that resolve the conflict") for step in steps)


def test_prompt_requires_concrete_research_actions():
    prompt = report_module.SYSTEM_PROMPT
    assert "at most three" in prompt
    assert "search query" in prompt and "type of source" in prompt and "claim to verify" in prompt
    assert "Do not give recommendations" in prompt
