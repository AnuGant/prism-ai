from copy import deepcopy
from unittest.mock import patch

from tavily.errors import InvalidAPIKeyError

from agents import load_sample_state
from agents.research import research
from state import initial_state


def test_research_appends_citable_web_sources(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    state = initial_state("  Which AI platform\n fits this team? ")
    state["sources"] = load_sample_state()["sources"][:1]
    state["search_queries"] = ["prior query"]
    original = deepcopy(state)

    result = {"url": "https://example.com/new", "title": "New guide", "content": "Evidence"}
    with patch("agents.research.TavilyClient") as client:
        client.return_value.search.return_value = {
            "results": [
                {"url": state["sources"][0]["url"], "content": "Duplicate from prior run"},
                result,
                result,
                {"url": "javascript:alert(1)", "content": "Invalid source URL"},
            ]
        }
        update = research(state)

    client.assert_called_once_with(api_key="test-key")
    client.return_value.search.assert_called_once_with(
        query="Which AI platform fits this team?", max_results=5, timeout=15
    )
    assert state == original
    assert update["search_queries"] == ["prior query", "Which AI platform fits this team?"]
    assert update["execution_log"] == ["research"]
    assert update["sources"] == [
        original["sources"][0],
        {
            "source_id": "S2",
            "source_type": "web",
            "title": "New guide",
            "url": "https://example.com/new",
            "filename": None,
            "page_number": None,
            "content": "Evidence",
        },
    ]


def test_research_reports_missing_key_without_calling_tavily(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "")
    with patch("agents.research.TavilyClient") as client:
        update = research(initial_state("Which platform should we pilot?"))

    client.assert_not_called()
    assert update["errors"] == ["Set TAVILY_API_KEY to enable web search."]


def test_research_reports_provider_error_without_exposing_details(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    state = initial_state("Which platform should we pilot?")
    state["errors"] = ["Prior error"]
    with patch("agents.research.TavilyClient") as client:
        client.return_value.search.side_effect = InvalidAPIKeyError("private detail")
        update = research(state)

    assert update["errors"] == [
        "Prior error",
        "Tavily denied access. Check your API key and permissions.",
    ]
    assert "sources" not in update


def test_research_reports_no_usable_sources(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    with patch("agents.research.TavilyClient") as client:
        client.return_value.search.return_value = {"results": []}
        update = research(initial_state("Which platform should we pilot?"))

    assert update["errors"] == ["Tavily returned no new usable sources."]


def test_research_filters_tavily_knowledge_pages(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    urls = [
        "https://tavily.com/knowledge/company/example",
        "https://www.tavily.com/knowledge?company=example",
        "https://tavily.com/blog/search",
        "https://example.com/knowledge/rag",
    ]
    with patch("agents.research.TavilyClient") as client:
        client.return_value.search.return_value = {
            "results": [{"url": url, "content": "Excerpt"} for url in urls]
        }
        update = research(initial_state("What is RAG?"))

    assert [(source["source_id"], source["url"]) for source in update["sources"]] == [
        ("S1", urls[2]), ("S2", urls[3])
    ]
