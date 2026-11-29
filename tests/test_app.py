from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from agents import load_sample_state


ROOT = Path(__file__).resolve().parents[1]
SUBTITLE = "Foundation demo. These results use synthetic evidence."


@pytest.fixture(autouse=True)
def offline_settings(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    for key in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL", "TAVILY_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def _run_app(fake_state=None, monkeypatch=None):
    if fake_state is not None:
        import graph
        monkeypatch.setattr(graph, "run_research", lambda question: fake_state)
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.text_area[0].set_value("Which enterprise AI platform should we pilot?")
    app.button[0].click().run()
    assert not app.exception
    return app


def _live_state():
    state = load_sample_state()
    for source in state["sources"]:
        source["title"] = source["title"].replace("Synthetic demonstration data — ", "")
    state["report"] = "# Live report\n\n## Executive summary\n\nPilot Northstar [S1] [S3].\n"
    state["errors"] = ["insights: LLM call failed (TimeoutError); used offline fallback."]
    return state


def test_link_citations_point_to_sources_list():
    import app as ui

    sources = load_sample_state()["sources"]
    linked = ui.link_citations("Audit export [S1] and unknown [S9].", sources)
    assert linked == "Audit export [[S1]](#sources) and unknown [S9]."


def test_snippet_ends_on_sentence_boundary():
    import app as ui

    sentence = "This sentence is exactly fifty characters long ok. "
    text = sentence * 12  # 600 characters
    short = ui.snippet(text)
    assert short.endswith("ok. …")
    assert len(short) <= ui.SNIPPET_CHARS + 2
    assert ui.snippet("Short text. Stays whole.") == "Short text. Stays whole."


def test_snippet_extends_to_next_sentence_when_first_sentence_is_long():
    import app as ui

    text = "word " * 90 + "end. Next sentence follows here and keeps going. " * 5
    short = ui.snippet(text.strip())
    assert short.endswith("end. …")


def test_report_rendered_once_with_single_sources_area():
    app = _run_app()

    assert [s.value for s in app.subheader] == ["Agent outputs"]  # no duplicated report sections
    assert [c.value for c in app.caption][0] == SUBTITLE
    report_blocks = [m.value for m in app.markdown if "# Research report:" in m.value]
    assert len(report_blocks) == 1
    report = report_blocks[0]
    assert report.count("Executive summary") == 1
    assert report.count("## Sources") == 1
    body, sources_section = report.split("## Sources", 1)
    assert "[[S1]](#sources)" in body
    assert "[[S" not in sources_section  # source entries are targets, not links
    assert "- [S1] Synthetic demonstration data — Northstar audit guide" in sources_section

    assert [e.label for e in app.expander][0] == "Source evidence (3)"
    evidence = "\n".join(m.value for m in app.expander[0].markdown)
    assert "https://example.com/northstar/audit" in evidence
    assert not app.warning
    assert app.status[0].label == "Research complete · 3 sources · 3 claims"
    assert [item.value for item in app.text] == ["✓ research", "✓ verify", "✓ insights", "✓ report"]


def test_live_run_hides_subtitle_shows_errors_and_fallback_sources(monkeypatch):
    app = _run_app(_live_state(), monkeypatch)

    assert SUBTITLE not in [c.value for c in app.caption]
    assert "LLM call failed" in app.warning[0].value
    assert [s.value for s in app.subheader] == ["Sources", "Agent outputs"]  # report had no Sources section
    markdown = "\n".join(m.value for m in app.markdown)
    assert "Pilot Northstar [[S1]](#sources) [[S3]](#sources)." in markdown


AGENT_EXPANDERS = ["Research agent", "Verification agent", "Insight agent", "Report builder"]


def _expander(app, label):
    return next(e for e in app.expander if e.label == label)


def _text(expander):
    """Expander Markdown with escape backslashes removed, i.e. roughly what the reader sees."""
    return "\n".join(m.value for m in expander.markdown).replace("\\", "")


def test_agent_outputs_render_from_fixture():
    app = _run_app()

    assert [e.label for e in app.expander][1:] == AGENT_EXPANDERS
    assert not any(e.proto.expanded for e in app.expander)  # all collapsed by default

    research = _text(_expander(app, "Research agent"))
    assert "enterprise AI platform audit log export" in research
    assert "Sources (3)" in research and "example.com/northstar/audit" in research

    verification = _text(_expander(app, "Verification agent"))
    for heading in ("Supported (1)", "Contradicted (1)", "Unverified (1)", "Contradictions", "Research gaps"):
        assert heading in verification
    assert "Northstar includes EU residency in its pilot plan" in verification
    assert "(no sources)" in verification

    insights = _text(_expander(app, "Insight agent"))
    assert "Northstar supports audit log export" in insights and "(S1)" in insights

    report_builder = _text(_expander(app, "Report builder"))
    assert "characters" in report_builder and "Citations in report body: 4 (2 distinct sources)" in report_builder
    assert "research" in report_builder and "No errors." in report_builder


def test_agent_outputs_handle_empty_and_missing_fields(monkeypatch):
    sparse = {"question": "q", "report": "", "sources": [], "verified_claims": None}
    app = _run_app(sparse, monkeypatch)

    assert [e.label for e in app.expander][1:] == AGENT_EXPANDERS
    assert "No search queries." in _text(_expander(app, "Research agent"))
    assert "No supported claims." in _text(_expander(app, "Verification agent"))
    assert "No insights." in _text(_expander(app, "Insight agent"))
    report_builder = _text(_expander(app, "Report builder"))
    assert "Report length: 0 characters" in report_builder
    assert "Citations in report body: 0 (0 distinct sources)" in report_builder


def test_citation_counts():
    import app as ui

    assert ui.citation_counts("A [S1] B [S1] [S2]. Not [x].") == (3, 2)
    report = "Body [S1] [S2].\n\n## Sources\n\n- [S1] One\n- [S2] Two\n- [S3] Three\n"
    assert ui.citation_counts(report) == (2, 2)  # the report's Sources list is not counted
    assert ui.citation_counts("") == (0, 0)


def test_app_warns_on_blank_question():
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.button[0].click().run()
    assert not app.exception
    assert app.warning[0].value == "Enter a research question."
