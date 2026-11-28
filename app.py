import re

import streamlit as st

from graph import live_research_configured, run_research


CITATION = re.compile(r"\[(S\d+)\]")
STATUS_LABELS = {
    "supported": "✅ Supported",
    "contradicted": "❌ Contradicted",
    "unverified": "❔ Unverified",
}


def source_anchor(source_id: str) -> str:
    return f"source-{source_id.lower()}"


def source_link(source: dict) -> str:
    """URL for web sources; in-page anchor for sources without a URL."""
    return source.get("url") or f"#{source_anchor(source['source_id'])}"


def link_citations(text: str, sources: list[dict]) -> str:
    """Turn [S1] into a Markdown link to the matching source. Unknown IDs stay as plain text."""
    by_id = {source["source_id"]: source for source in sources}

    def replace(match: re.Match) -> str:
        source = by_id.get(match.group(1))
        if source is None:
            return match.group(0)
        return f"[[{match.group(1)}]]({source_link(source)})"

    return CITATION.sub(replace, text)


def cite(source_ids: list[str], sources: list[dict]) -> str:
    return link_citations(" ".join(f"[{source_id}]" for source_id in source_ids), sources)


def source_location(source: dict) -> str:
    if source.get("url"):
        return source["url"]
    location = source.get("filename") or "unknown document"
    if source.get("page_number"):
        location += f", page {source['page_number']}"
    return location


def render_results(state: dict) -> None:
    sources = state["sources"]

    st.subheader("Executive summary")
    st.markdown(link_citations(state["report"], sources))

    st.subheader("Key insights")
    if state["insights"]:
        for insight in state["insights"]:
            st.markdown(f"- {insight['finding']} {cite(insight['source_ids'], sources)}")
    else:
        st.info("No insights generated.")

    st.subheader("Claims by status")
    for status, label in STATUS_LABELS.items():
        claims = [claim for claim in state["verified_claims"] if claim["status"] == status]
        with st.expander(f"{label} ({len(claims)})", expanded=bool(claims)):
            if not claims:
                st.caption("None.")
            for claim in claims:
                citations = cite(claim["source_ids"], sources) or "_no sources_"
                st.markdown(f"- {claim['claim']} {citations}")

    st.subheader("Contradictions and gaps")
    col_contradictions, col_gaps = st.columns(2)
    with col_contradictions:
        st.markdown("**Contradictions**")
        for item in state["contradictions"] or ["None found."]:
            st.markdown(f"- {link_citations(item, sources)}")
    with col_gaps:
        st.markdown("**Research gaps**")
        for item in state["research_gaps"] or ["None found."]:
            st.markdown(f"- {link_citations(item, sources)}")

    st.subheader("Sources")
    for source in sources:
        st.markdown(f'<a id="{source_anchor(source["source_id"])}"></a>', unsafe_allow_html=True)
        st.markdown(
            f"**[{source['source_id']}]** [{source['title']}]({source_link(source)})  \n"
            f"{source['source_type']} · {source_location(source)}",
        )
        st.caption(source["content"])


def main() -> None:
    st.set_page_config(page_title="PRISM AI", layout="wide")
    st.title("PRISM AI")
    if not live_research_configured():
        st.caption("Demo mode. Reports use synthetic evidence.")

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
                    for step in state["execution_log"]:
                        st.text(f"✓ {step}")
                    for error in state["errors"]:
                        st.text(f"⚠️ {error}")
                    status.update(
                        label=f"Research complete · {len(state['sources'])} sources · "
                        f"{len(state['verified_claims'])} claims",
                        state="error" if state["errors"] else "complete",
                    )
                    st.session_state["result"] = state
        else:
            st.warning("Enter a research question.")

    if "result" in st.session_state:
        render_results(st.session_state["result"])


if __name__ == "__main__":
    main()
