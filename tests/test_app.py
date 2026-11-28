from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from agents import load_sample_state


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def offline_settings(monkeypatch):
    monkeypatch.setattr(config, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)


def _run_app():
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.text_area[0].set_value("Which enterprise AI platform should we pilot?")
    app.button[0].click().run()
    assert not app.exception
    return app


def test_link_citations_points_to_sources():
    import app as ui

    sources = load_sample_state()["sources"]
    linked = ui.link_citations("Audit export [S1] and unknown [S9].", sources)
    assert "[[S1]](https://example.com/northstar/audit)" in linked
    assert "[S9]" in linked and "[[S9]]" not in linked


def test_link_citations_uses_anchor_for_document_source():
    import app as ui

    doc = {"source_id": "S4", "source_type": "document", "title": "Pilot report",
           "url": None, "filename": "pilot.pdf", "page_number": 2, "content": "x"}
    assert ui.link_citations("Terms [S4].", [doc]) == "Terms [[S4]](#source-s4)."
    assert ui.source_location(doc) == "pilot.pdf, page 2"


def test_app_renders_all_sections():
    app = _run_app()
    subheaders = [item.value for item in app.subheader]
    assert subheaders == [
        "Executive summary", "Key insights", "Claims by status",
        "Contradictions and gaps", "Sources",
    ]
    markdown = "\n".join(item.value for item in app.markdown)
    assert "[[S1]](https://example.com/northstar/audit)" in markdown
    assert "Northstar supports audit log export." in markdown
    assert "Meridian's EU prompt storage does not extend to backups." in markdown
    assert "Confirm Northstar pilot pricing" in markdown
    labels = [item.label for item in app.expander]
    assert labels == ["✅ Supported (1)", "❌ Contradicted (1)", "❔ Unverified (1)"]
    assert app.status[0].label == "Research complete · 3 sources · 3 claims"
    assert [item.value for item in app.text] == ["✓ research", "✓ verify", "✓ insights", "✓ report"]


def test_app_warns_on_blank_question():
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    app.button[0].click().run()
    assert not app.exception
    assert app.warning[0].value == "Enter a research question."
