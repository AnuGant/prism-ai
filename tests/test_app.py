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

    assert [t.label for t in app.tabs] == ["Report", "Evidence", "Agent outputs"]
    assert [t.value for t in app.title] == ["Evidence"]
    assert [h.value for h in app.header] == ["Claims by status", "Contradictions and gaps", "Source list"]
    assert not app.subheader
    assert next(c.value for c in app.caption) == SUBTITLE
    report_blocks = [m.value for m in app.markdown if "# Research report:" in m.value]
    assert len(report_blocks) == 1
    report = report_blocks[0]
    assert report.count("Executive summary") == 1
    assert report.count("## Sources") == 1
    body, sources_section = report.split("## Sources", 1)
    assert "[[S1]](#sources)" in body
    assert "[[S" not in sources_section  # source entries are targets, not links
    assert "- [S1] Synthetic demonstration data — Northstar audit guide" in sources_section

    assert next(e.label for e in app.expander) == "Source evidence (3)"
    evidence = "\n".join(m.value for m in _expander(app, "Source evidence (3)").markdown)
    assert "https://example.com/northstar/audit" in evidence
    assert not app.warning
    assert app.status[0].label == "Research complete · 3 sources · 3 claims"
    assert [item.value for item in app.text] == ["✓ research", "✓ verify", "✓ insights", "✓ report"]


def test_live_run_hides_subtitle_shows_errors_and_fallback_sources(monkeypatch):
    app = _run_app(_live_state(), monkeypatch)

    assert SUBTITLE not in [c.value for c in app.caption]
    assert "LLM call failed" in app.warning[0].value
    assert app.warning[0].proto.title == "Issues during research"
    assert app.status[0].label == "Research finished with errors · 3 sources · 3 claims"
    # report had no Sources section, so a fallback list (with the #sources anchor) is added in the Report tab
    assert next(h.value for h in app.header) == "Sources"
    markdown = "\n".join(m.value for m in app.markdown)
    assert "Pilot Northstar [[S1]](#sources) [[S3]](#sources)." in markdown


AGENT_EXPANDERS = ["Research agent", "Verification agent", "Insight agent", "Report builder"]


def _agent_titles(app):
    """Agent expander titles without the colored dot prefix."""
    return [e.label.split("} ", 1)[1] for e in app.expander if e.label.startswith(":color[●]")]


def _expander(app, label):
    return next(e for e in app.expander if e.label == label or e.label.endswith("} " + label))


def _text(expander):
    """Expander Markdown with escape backslashes removed, i.e. roughly what the reader sees."""
    return "\n".join(m.value for m in expander.markdown).replace("\\", "")


def test_agent_outputs_render_from_fixture():
    app = _run_app()

    assert _agent_titles(app) == AGENT_EXPANDERS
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

    assert _agent_titles(app) == AGENT_EXPANDERS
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


def test_agent_dots_use_agent_colors():
    import app as ui

    app = _run_app()
    labels = [e.label for e in app.expander if e.label.startswith(":color[●]")]
    for label, agent in zip(labels, ui.AGENTS.values()):
        assert label == f':color[●]{{foreground="{agent['color']}"}} {agent['title']}'


def test_metrics_row_counts_fixture():
    app = _run_app()
    metrics = {m.label: m.value for m in app.metric}
    assert metrics == {"Sources": "3", "Supported": "1", "Contradicted": "1", "Unverified": "1", "Gaps": "1"}


def test_download_button_offers_report():
    app = _run_app()
    button = app.download_button[0]
    assert button.label == "Download report (PDF)"
    assert not button.proto.disabled


def test_sample_question_fills_input():
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    assert list(app.pills[0].options) == [
        "Compare Microsoft Copilot and Google Gemini for enterprise use",
        "What is RAG?",
        "What are the pros and cons of vector databases?",
    ]
    app.pills[0].set_value("What is RAG?").run()
    assert not app.exception
    assert app.text_area[0].value == "What is RAG?"
    assert app.pills[0].value is None  # selection cleared so the same sample can be picked again
    assert not app.status  # choosing a sample does not start research


def test_pipeline_strip_marks_finished_steps():
    import app as ui

    before = ui.pipeline_strip_html()
    assert "Question" in before and "Report" in before and "✓" not in before
    after = ui.pipeline_strip_html(["research", "verify", "insights", "report"])
    assert after.count("✓") == 4
    for agent in ui.AGENTS.values():
        assert agent["color"] in after


def test_report_pdf_from_fixture_report():
    import app as ui

    pdf = ui.report_pdf(load_sample_state()["report"])
    assert isinstance(pdf, bytes) and pdf.startswith(b"%PDF")


def test_report_pdf_handles_typographic_and_unencodable_characters():
    import app as ui

    report = (
        "# Research report: \u201cWhat is RAG?\u201d\n\n"
        "## Executive summary\n\n"
        "It\u2019s fast \u2014 2\u20133\u00a0s\u2026 \u2022 see [S1].\n\n"
        "- Non-Latin text \u6f22\u5b57 and emoji \U0001F600 [S1]\n\n"
        "## Sources\n\n- [S1] Title \u2014 https://example.com/" + "a" * 300 + "\n"
    )
    pdf = ui.report_pdf(report)
    assert pdf.startswith(b"%PDF")
    assert ui.pdf_safe("\u201cHi\u201d \u2014 it\u2019s\u2026\u00a0\u2022") == '"Hi" - it\'s... -'
    assert ui.pdf_safe("\u6f22") == "?"  # replaced instead of raising


def test_report_pdf_strips_markdown_links():
    import app as ui

    assert ui._pdf_inline("See **this** [docs](https://x.org) and [https://y.org](https://y.org)") == (
        "See this docs (https://x.org) and https://y.org"
    )
