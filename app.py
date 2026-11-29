import re

import streamlit as st

from agents import load_sample_state
from graph import run_research


CITATION = re.compile(r"\[(S\d+)\]")
SOURCES_HEADING = re.compile(r"^#{1,6}[ \t]+Sources[ \t]*$", re.MULTILINE | re.IGNORECASE)
SOURCES_ANCHOR = "#sources"  # Streamlit's auto-generated anchor for a "Sources" heading
SENTENCE_END = re.compile(r"[.!?][\"')\]]*(?=\s|$)")
MARKDOWN_SPECIAL = re.compile(r"([\\`*_{}\[\]<>()#+\-.!|~$])")
SNIPPET_CHARS = 400


def link_citations(text: str, sources: list[dict]) -> str:
    """Turn each known [S1] into a link to the visible Sources list. Unknown IDs stay plain text."""
    known = {source["source_id"] for source in sources}

    def replace(match: re.Match) -> str:
        if match.group(1) not in known:
            return match.group(0)
        return f"[[{match.group(1)}]]({SOURCES_ANCHOR})"

    return CITATION.sub(replace, text)


def has_sources_section(report: str) -> bool:
    return bool(SOURCES_HEADING.search(report))


def link_report(report: str, sources: list[dict]) -> str:
    """Link citations in the report body; leave the report's own Sources list unlinked."""
    match = SOURCES_HEADING.search(report)
    if not match:
        return link_citations(report, sources)
    return link_citations(report[: match.start()], sources) + report[match.start():]


def escape_markdown(text: str) -> str:
    """Show external text literally instead of letting it render as Markdown."""
    return MARKDOWN_SPECIAL.sub(r"\\\1", " ".join(str(text).split()))


def snippet(text: str, limit: int = SNIPPET_CHARS) -> str:
    """Shorten to about `limit` characters, ending on a sentence boundary, with an ellipsis."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    ends = [m.end() for m in SENTENCE_END.finditer(text)]
    before = [end for end in ends if end <= limit]
    after = [end for end in ends if limit < end <= limit * 1.5]
    if before:
        cut = before[-1]
    elif after:
        cut = after[0]
    else:  # one very long sentence: fall back to a word boundary
        cut = text.rfind(" ", 0, limit) if " " in text[:limit] else limit
    shortened = text[:cut].rstrip()
    return shortened if cut >= len(text) else f"{shortened} …"


def source_location(source: dict) -> str:
    if source.get("url"):
        return source["url"]
    location = source.get("filename") or "unknown document"
    if source.get("page_number"):
        location += f", page {source['page_number']}"
    return location


def is_synthetic(state: dict) -> bool:
    return state.get("sources") == load_sample_state()["sources"]


def render_sources_list(sources: list[dict]) -> None:
    """Fallback when the report has no Sources section, so citations still have a target."""
    st.subheader("Sources")
    for source in sources:
        st.markdown(
            f"- **\\[{source['source_id']}\\]** {escape_markdown(source['title'])} — "
            f"{escape_markdown(source_location(source))}"
        )


def render_source_evidence(sources: list[dict]) -> None:
    with st.expander(f"Source evidence ({len(sources)})", expanded=False):
        if not sources:
            st.caption("No sources.")
        for source in sources:
            title = escape_markdown(source["title"])
            if source.get("url"):
                heading = f"**\\[{source['source_id']}\\]** [{title}]({source['url']})"
            else:
                heading = f"**\\[{source['source_id']}\\]** {title} — {escape_markdown(source_location(source))}"
            st.markdown(heading)
            st.caption(escape_markdown(snippet(source["content"])))


def _items(state: dict, key: str) -> list:
    """Read a list field defensively: missing or null becomes an empty list."""
    value = state.get(key)
    return value if isinstance(value, list) else []


def _bullets(items: list, empty: str) -> str:
    if not items:
        return f"_{empty}_"
    return "\n".join(f"- {escape_markdown(item)}" for item in items)


def _ids(source_ids) -> str:
    ids = [str(i) for i in source_ids or []]
    return ", ".join(ids) if ids else "no sources"


def report_body(report: str) -> str:
    """The report without its own Sources section."""
    match = SOURCES_HEADING.search(report or "")
    return (report or "")[: match.start()] if match else (report or "")


def citation_counts(report: str) -> tuple[int, int]:
    """[S#] citations in the report body (not its Sources list) and how many distinct sources they cite."""
    found = CITATION.findall(report_body(report))
    return len(found), len(set(found))


def render_agent_outputs(state: dict) -> None:
    st.subheader("Agent outputs")

    sources = _items(state, "sources")
    with st.expander("Research agent", expanded=False):
        st.markdown("**Search queries**")
        st.markdown(_bullets(_items(state, "search_queries"), "No search queries."))
        st.markdown(f"**Sources ({len(sources)})**")
        if not sources:
            st.markdown("_No sources._")
        for source in sources:
            title = escape_markdown(source.get("title") or "Untitled")
            url = source.get("url")
            location = f"[{escape_markdown(url)}](<{url}>)" if url else escape_markdown(source_location(source))
            st.markdown(f"- **\\[{source.get('source_id', '?')}\\]** {title} — {location}")

    claims = _items(state, "verified_claims")
    with st.expander("Verification agent", expanded=False):
        for status in ("supported", "contradicted", "unverified"):
            group = [c for c in claims if c.get("status") == status]
            st.markdown(f"**{status.capitalize()} ({len(group)})**")
            st.markdown(_bullets(
                [f"{c.get('claim', '')} ({_ids(c.get('source_ids'))})" for c in group],
                f"No {status} claims.",
            ))
        st.markdown("**Contradictions**")
        st.markdown(_bullets(_items(state, "contradictions"), "No contradictions."))
        st.markdown("**Research gaps**")
        st.markdown(_bullets(_items(state, "research_gaps"), "No research gaps."))

    insights = _items(state, "insights")
    with st.expander("Insight agent", expanded=False):
        st.markdown(_bullets(
            [f"{i.get('finding', '')} ({_ids(i.get('source_ids'))})" for i in insights],
            "No insights.",
        ))

    report = state.get("report") or ""
    total, distinct = citation_counts(report)
    with st.expander("Report builder", expanded=False):
        st.markdown(
            f"- Report length: {len(report):,} characters\n"
            f"- Citations in report body: {total} ({distinct} distinct sources)"
        )
        st.markdown("**Execution log (whole run)**")
        st.markdown(_bullets(_items(state, "execution_log"), "No steps logged."))
        st.markdown("**Errors (whole run)**")
        st.markdown(_bullets(_items(state, "errors"), "No errors."))


def render_results(state: dict) -> None:
    errors = _items(state, "errors")
    if errors:
        st.warning("**Issues during research**\n\n" + "\n".join(f"- {escape_markdown(e)}" for e in errors))

    sources = _items(state, "sources")
    report = state.get("report") or ""
    st.markdown(link_report(report, sources))
    if not has_sources_section(report):
        render_sources_list(sources)

    render_source_evidence(sources)
    render_agent_outputs(state)


def main() -> None:
    st.set_page_config(page_title="PRISM AI", layout="wide")
    st.title("PRISM AI")
    subtitle = st.empty()

    with st.form("research"):
        question = st.text_area("Research question")
        submitted = st.form_submit_button("Start Research")

    status_area = st.empty()

    if submitted:
        if question.strip():
            with status_area.status("Running research…", expanded=False) as status:
                try:
                    state = run_research(question)
                except Exception:
                    status.update(label="Research failed. Check the application settings and retry.", state="error")
                    st.session_state.pop("result", None)
                else:
                    for step in _items(state, "execution_log"):
                        st.text(f"✓ {step}")
                    for error in _items(state, "errors"):
                        st.text(f"⚠️ {error}")
                    status.update(
                        label=f"Research complete · {len(_items(state, 'sources'))} sources · "
                        f"{len(_items(state, 'verified_claims'))} claims",
                        state="error" if _items(state, "errors") else "complete",
                    )
                    st.session_state["result"] = state
        else:
            st.warning("Enter a research question.")

    if "result" in st.session_state:
        result = st.session_state["result"]
        if is_synthetic(result):
            subtitle.caption("Foundation demo. These results use synthetic evidence.")
        render_results(result)


if __name__ == "__main__":
    main()
