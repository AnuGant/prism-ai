from urllib.parse import urlsplit

from requests.exceptions import RequestException
from tavily import TavilyClient
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    TimeoutError as TavilyTimeoutError,
    UsageLimitExceededError,
)

from agents import load_sample_state
from config import load_settings
from state import ResearchState, Source, StateUpdate


def research(state: ResearchState) -> StateUpdate:
    """Collect web evidence using Tavily and return the retriever's state updates."""
    update: StateUpdate = {"execution_log": [*state["execution_log"], "research"]}
    query = " ".join(state["question"].split())[:400].rstrip()
    if not query:
        return update | {"errors": [*state["errors"], "Enter a question to search."]}

    key = load_settings().tavily_api_key
    if not key:
        return update | {
            "errors": [*state["errors"], "Set TAVILY_API_KEY to enable web search."]
        }

    update["search_queries"] = [*state["search_queries"], query]
    try:
        response = TavilyClient(api_key=key).search(
            query=query, max_results=5, timeout=15
        )
    except (InvalidAPIKeyError, ForbiddenError):
        message = "Tavily denied access. Check your API key and permissions."
    except UsageLimitExceededError:
        message = "Tavily usage limit reached."
    except (TavilyTimeoutError, RequestException, BadRequestError):
        message = "Tavily search failed. Try again or check your Tavily account."
    else:
        results = response.get("results") if isinstance(response, dict) else None
        if isinstance(results, list):
            sources = _append_sources(state["sources"], results[:5])
            if len(sources) > len(state["sources"]):
                return update | {"sources": sources}
            message = "Tavily returned no new usable sources."
        else:
            message = "Tavily returned an unexpected search response."

    return update | {"errors": [*state["errors"], message]}


def _append_sources(existing: list[Source], results: list[object]) -> list[Source]:
    sources = list(existing)
    urls = {source["url"] for source in existing}
    for result in results:
        if not isinstance(result, dict):
            continue
        url, content = result.get("url"), result.get("content")
        if not isinstance(url, str) or not isinstance(content, str):
            continue
        url = url.strip()
        content = content.strip()
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            continue
        host = parts.hostname.rstrip(".")
        if host in {"tavily.com", "www.tavily.com"} and (
            parts.path == "/knowledge" or parts.path.startswith("/knowledge/")
        ):
            continue
        if not content or url in urls:
            continue
        title = result.get("title")
        sources.append({
            "source_id": f"S{len(sources) + 1}",
            "source_type": "web",
            "title": title.strip() if isinstance(title, str) and title.strip() else url,
            "url": url,
            "filename": None,
            "page_number": None,
            "content": content[:2000],
        })
        urls.add(url)
    return sources


def demo_research(state: ResearchState) -> StateUpdate:
    sample = load_sample_state()
    return {
        "search_queries": sample["search_queries"],
        "sources": sample["sources"],
        "execution_log": [*state["execution_log"], "research"],
    }
