import base64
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

# One spectrum color per agent, in pipeline order. Keys match execution_log entries.
AGENTS = {
    "research": {"label": "Research", "title": "Research agent", "color": "#2563EB"},
    "verify": {"label": "Verify", "title": "Verification agent", "color": "#059669"},
    "insights": {"label": "Insights", "title": "Insight agent", "color": "#D97706"},
    "report": {"label": "Report", "title": "Report builder", "color": "#DC2626"},
}
ACCENT = "#7C3AED"  # matches primaryColor in .streamlit/config.toml
SPECTRUM = f"linear-gradient(90deg, {ACCENT}, {', '.join(a['color'] for a in AGENTS.values())})"

TAGLINE = "Breaking one research question into multiple perspectives and synthesizing evidence-backed insights."
SUBTAGLINE = "Multi-agent deep research with verified, cited answers."
SAMPLE_QUESTIONS = [
    "Compare Microsoft Copilot and Google Gemini for enterprise use",
    "What is RAG?",
    "What are the pros and cons of vector databases?",
]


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
    st.header("Sources")  # keeps the #sources anchor that citations link to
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
    def agent_label(key: str) -> str:
        agent = AGENTS[key]
        return f':color[●]{{foreground="{agent["color"]}"}} {agent["title"]}'

    sources = _items(state, "sources")
    with st.expander(agent_label("research"), expanded=False):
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
    with st.expander(agent_label("verify"), expanded=False):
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
    with st.expander(agent_label("insights"), expanded=False):
        st.markdown(_bullets(
            [f"{i.get('finding', '')} ({_ids(i.get('source_ids'))})" for i in insights],
            "No insights.",
        ))

    report = state.get("report") or ""
    total, distinct = citation_counts(report)
    with st.expander(agent_label("report"), expanded=False):
        st.markdown(
            f"- Report length: {len(report):,} characters\n"
            f"- Citations in report body: {total} ({distinct} distinct sources)"
        )
        st.markdown("**Execution log (whole run)**")
        st.markdown(_bullets(_items(state, "execution_log"), "No steps logged."))
        st.markdown("**Errors (whole run)**")
        st.markdown(_bullets(_items(state, "errors"), "No errors."))


# ---------- PDF export ----------

PDF_REPLACEMENTS = {
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
    "–": "-", "—": "-", "―": "-", "−": "-", "‐": "-", "‑": "-",
    "•": "-", "●": "-", "◦": "-", "‣": "-", "⁃": "-",
    "…": "...", "→": "->", "←": "<-", "✓": "v", "✔": "v",
    " ": " ", " ": " ", " ": " ", " ": " ", " ": " ",
    "​": "", "‌": "", "‍": "", "﻿": "",
}
MD_LINK = re.compile(r"\[([^\]]+)\]\(<?([^)>\s]+)>?\)")
MD_EMPHASIS = re.compile(r"(\*\*|__|`)")


def pdf_safe(text: str) -> str:
    """Map typographic characters to ASCII and replace anything the PDF core font can't encode."""
    for char, plain in PDF_REPLACEMENTS.items():
        text = text.replace(char, plain)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _pdf_inline(text: str) -> str:
    text = MD_LINK.sub(lambda m: m.group(1) if m.group(1) == m.group(2) else f"{m.group(1)} ({m.group(2)})", text)
    text = MD_EMPHASIS.sub("", text).replace("\\", "")
    return pdf_safe(" ".join(text.split()))


def report_pdf(report: str) -> bytes:
    """Render the Markdown report (title, headings, paragraphs, bullets, sources) as a PDF."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    margin = 18
    pdf.set_margins(margin, margin, margin)
    pdf.add_page()
    pdf.set_title("PRISM AI research report")

    def write(text: str, size: float, style: str = "", indent: float = 0, before: float = 0, after: float = 1.5):
        pdf.ln(before)
        pdf.set_font("Helvetica", style, size)
        pdf.set_left_margin(margin + indent)  # keeps wrapped bullet lines indented
        pdf.set_x(margin + indent)
        pdf.multi_cell(0, size * 0.5, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_left_margin(margin)
        pdf.ln(after)

    lines = (report or "").splitlines()
    if not any(line.startswith("# ") for line in lines):
        write("PRISM AI research report", 18, "B", after=3)
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            write(_pdf_inline(line[2:]), 18, "B", after=3)
        elif line.startswith("## "):
            write(_pdf_inline(line[3:]), 14, "B", before=4, after=1)
        elif line.startswith(("### ", "#### ")):
            write(_pdf_inline(line.split(" ", 1)[1]), 12, "B", before=2, after=0.5)
        elif line.startswith(("- ", "* ")):
            pdf.set_font("Helvetica", "", 11)
            pdf.set_x(margin + 4)
            pdf.cell(4, 5.5, "-")
            write(_pdf_inline(line[2:]), 11, indent=8, after=0.5)
        else:
            write(_pdf_inline(line), 11, after=2)
    return bytes(pdf.output())


# ---------- Header, styling and pipeline strip ----------

LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 72 56" width="72" height="56">
  <defs>
    <linearGradient id="prismEdge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{accent}"/><stop offset="1" stop-color="{c1}"/>
    </linearGradient>
  </defs>
  <g stroke="#94A3B8" stroke-width="0.8" opacity="0.35" fill="#94A3B8">
    <line x1="6" y1="8" x2="22" y2="4"/><line x1="22" y1="4" x2="52" y2="6"/>
    <line x1="52" y1="6" x2="68" y2="12"/><line x1="4" y1="48" x2="20" y2="52"/>
    <line x1="56" y1="52" x2="68" y2="46"/>
    <circle cx="6" cy="8" r="1.6"/><circle cx="22" cy="4" r="1.6"/><circle cx="52" cy="6" r="1.6"/>
    <circle cx="68" cy="12" r="1.6"/><circle cx="4" cy="48" r="1.6"/><circle cx="20" cy="52" r="1.6"/>
    <circle cx="56" cy="52" r="1.6"/><circle cx="68" cy="46" r="1.6"/>
  </g>
  <line x1="2" y1="33" x2="27" y2="29" stroke="#94A3B8" stroke-width="4.6" stroke-linecap="round"/>
  <line x1="2" y1="33" x2="27" y2="29" stroke="#FFFFFF" stroke-width="2.8" stroke-linecap="round"/>
  {rays}
  <polygon points="36,8 20,46 52,46" fill="#FFFFFF" fill-opacity="0.18"
           stroke="url(#prismEdge)" stroke-width="3.2" stroke-linejoin="round"/>
</svg>
"""


def logo_data_uri() -> str:
    """st.html sanitizes inline <svg>, so the logo is embedded as an image data URI."""
    return "data:image/svg+xml;base64," + base64.b64encode(logo_svg().encode()).decode()


def logo_svg() -> str:
    colors = [a["color"] for a in AGENTS.values()]
    ends = [(70, 18), (70, 26), (70, 34), (70, 42)]
    rays = "".join(
        f'<line x1="44" y1="29" x2="{x}" y2="{y}" stroke="{color}" stroke-width="3.2" stroke-linecap="round"/>'
        for color, (x, y) in zip(reversed(colors), ends)
    )
    return LOGO_SVG.format(accent=ACCENT, c1=colors[0], rays=rays)


BORDER_GRAY = "#D1D5DB"
DIVIDER_GRAY = "#E5E7EB"
TAB_SCOPE = ".st-key-prism_tabs"
CONTENT = '[class*="st-key-prism_tab_"]'  # the three tab bodies

STYLE = f"""
<style>
/* Header */
.prism-header {{ display: flex; align-items: center; gap: 18px; text-align: left; }}
.prism-logo {{ height: 4.2rem; width: auto; flex: none; }}
.prism-title {{
  font-size: 3.5rem !important; font-weight: 800; line-height: 1.05; margin: 0; padding: 0 !important;
  letter-spacing: -0.02em; background: {SPECTRUM}; -webkit-background-clip: text; background-clip: text;
  color: transparent; -webkit-text-fill-color: transparent;
}}
.prism-tagline {{ font-size: 1.05rem; font-weight: 600; line-height: 1.5; margin: 10px 0 0; }}
.prism-subtagline {{ font-size: 0.9rem; opacity: 0.65; line-height: 1.5; margin: 2px 0 0; }}
.prism-rule {{ height: 3px; border-radius: 2px; background: {SPECTRUM}; margin: 14px 0 6px; }}

/* Pipeline strip */
.prism-strip {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px;
  font-size: 0.92rem; line-height: 1.5; text-align: left; }}
.prism-strip .dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; }}
.prism-strip .arrow {{ opacity: 0.5; }}
.prism-strip .done {{ font-weight: 700; }}

/* Tabs: bordered, rounded top corners; the active tab joins the content area.
   Targets ARIA roles, which stay stable across Streamlit's tab implementations. */
{TAB_SCOPE} [role="tablist"] {{ gap: 6px; border-bottom: 1px solid {BORDER_GRAY}; overflow: visible; box-shadow: none; }}
{TAB_SCOPE} [role="tablist"]::before, {TAB_SCOPE} [role="tablist"]::after {{ display: none; }}
{TAB_SCOPE} .react-aria-SelectionIndicator, {TAB_SCOPE} [data-baseweb="tab-highlight"],
{TAB_SCOPE} [data-baseweb="tab-border"] {{ display: none !important; }}
{TAB_SCOPE} [role="tab"] {{
  border: 1px solid {BORDER_GRAY}; border-radius: 8px 8px 0 0; padding: 8px 20px !important;
  margin-bottom: -1px; height: auto; background: #F9FAFB;
}}
{TAB_SCOPE} [role="tab"] p {{ font-size: 1.1rem !important; font-weight: 500; }}
{TAB_SCOPE} [role="tab"][aria-selected="true"] {{
  border-color: {ACCENT}; border-bottom-color: #FFFFFF; background: #FFFFFF;
}}
{TAB_SCOPE} [role="tab"][aria-selected="true"] p {{ color: {ACCENT}; font-weight: 700; }}

/* Reading column and heading scale (same in all three tabs) */
{CONTENT} {{ text-align: left; }}
{CONTENT} p, {CONTENT} li {{ line-height: 1.6; }}
.st-key-prism_tab_report {{ max-width: 860px; }}
{CONTENT} h1 {{ font-size: 2rem !important; font-weight: 700; line-height: 1.25; margin: 0.4rem 0 0.6rem !important; padding: 0 !important; }}
{CONTENT} h2 {{
  font-size: 1.4rem !important; font-weight: 700; line-height: 1.3;
  margin: 2.2rem 0 0.5rem !important; padding: 1.4rem 0 0 !important; border-top: 1px solid {DIVIDER_GRAY};
}}
{CONTENT} h2::after {{
  content: ""; display: block; width: 44px; height: 3px; border-radius: 2px; background: {SPECTRUM}; margin-top: 8px;
}}
{CONTENT} h3, {CONTENT} h4 {{
  font-size: 1.1rem !important; font-weight: 700; line-height: 1.4; margin: 1.2rem 0 0.3rem !important; padding: 0 !important;
}}
</style>
"""


def render_header() -> None:
    st.html(STYLE)
    st.html(
        f'<div class="prism-header">'
        f'<img class="prism-logo" alt="PRISM AI logo" src="{logo_data_uri()}"/>'
        f'<div><h1 class="prism-title">PRISM AI</h1></div></div>'
        f'<p class="prism-tagline">{TAGLINE}</p>'
        f'<p class="prism-subtagline">{SUBTAGLINE}</p>'
        f'<div class="prism-rule"></div>'
    )


def pipeline_strip_html(done: list[str] | None = None) -> str:
    """Question → Research → Verify → Insights → Report. Finished steps are bold with a check."""
    done = done or []
    steps = [f'<span><span class="dot" style="background:{ACCENT}"></span>Question</span>']
    for key, agent in AGENTS.items():
        finished = key in done
        label = f"{agent['label']} ✓" if finished else agent["label"]
        steps.append(
            f'<span class="{"done" if finished else ""}">'
            f'<span class="dot" style="background:{agent["color"]}"></span>{label}</span>'
        )
    return '<div class="prism-strip">' + '<span class="arrow">→</span>'.join(steps) + "</div>"


def _use_sample() -> None:
    choice = st.session_state.get("sample_question")
    if choice:
        st.session_state["question"] = choice
    st.session_state["sample_question"] = None


# ---------- Results ----------

def render_metrics(state: dict) -> None:
    claims = _items(state, "verified_claims")
    counts = {s: sum(c.get("status") == s for c in claims) for s in ("supported", "contradicted", "unverified")}
    with st.container(horizontal=True):
        st.metric("Sources", len(_items(state, "sources")))
        st.metric("Supported", counts["supported"])
        st.metric("Contradicted", counts["contradicted"])
        st.metric("Unverified", counts["unverified"])
        st.metric("Gaps", len(_items(state, "research_gaps")))


def render_evidence(state: dict) -> None:
    sources = _items(state, "sources")
    claims = _items(state, "verified_claims")

    st.title("Evidence", anchor=False)
    st.header("Claims by status", anchor=False)
    for status in ("supported", "contradicted", "unverified"):
        group = [c for c in claims if c.get("status") == status]
        st.markdown(f"#### {status.capitalize()} ({len(group)})")
        st.markdown(_bullets(
            [f"{c.get('claim', '')} ({_ids(c.get('source_ids'))})" for c in group],
            f"No {status} claims.",
        ))

    st.header("Contradictions and gaps", anchor=False)
    st.markdown("#### Contradictions")
    st.markdown(_bullets(_items(state, "contradictions"), "No contradictions."))
    st.markdown("#### Research gaps")
    st.markdown(_bullets(_items(state, "research_gaps"), "No research gaps."))

    st.header("Source list", anchor=False)
    if not sources:
        st.markdown("_No sources._")
    for source in sources:
        title = escape_markdown(source.get("title") or "Untitled")
        url = source.get("url")
        linked = f"[{title}](<{url}>)" if url else f"{title} — {escape_markdown(source_location(source))}"
        st.markdown(f"- **\\[{source.get('source_id', '?')}\\]** {linked}")
    render_source_evidence(sources)


def render_results(state: dict) -> None:
    errors = _items(state, "errors")
    if errors:
        st.warning("\n".join(f"- {escape_markdown(e)}" for e in errors), title="Issues during research")

    render_metrics(state)

    sources = _items(state, "sources")
    report = state.get("report") or ""
    with st.container(key="prism_tabs"):
        report_tab, evidence_tab, agents_tab = st.tabs(["Report", "Evidence", "Agent outputs"])
    with report_tab:
        with st.container(key="prism_tab_report"):
            try:
                pdf = report_pdf(report) if report else b""
            except Exception:  # never let PDF export break the page
                pdf = b""
            st.download_button(
                "Download report (PDF)", data=pdf, file_name="prism-ai-report.pdf",
                mime="application/pdf", icon=":material/download:", on_click="ignore",
                disabled=not pdf,
            )
            st.markdown(link_report(report, sources))
            if not has_sources_section(report):
                render_sources_list(sources)
    with evidence_tab:
        with st.container(key="prism_tab_evidence"):
            render_evidence(state)
    with agents_tab:
        with st.container(key="prism_tab_agents"):
            render_agent_outputs(state)


def main() -> None:
    st.set_page_config(page_title="PRISM AI", layout="wide")
    render_header()
    strip = st.empty()
    strip.html(pipeline_strip_html())
    subtitle = st.empty()

    st.pills(
        "Try a sample question", SAMPLE_QUESTIONS, key="sample_question", on_change=_use_sample,
    )
    with st.form("research"):
        question = st.text_area("Research question", key="question")
        submitted = st.form_submit_button("Start Research", type="primary")

    status_area = st.empty()

    if submitted:
        if question.strip():
            status = status_area.status("Running research…", expanded=False)
            try:
                with st.spinner("Searching, verifying and writing the report…", show_time=True):
                    state = run_research(question)
            except Exception:
                status.update(label="Research failed. Check the application settings and retry.", state="error")
                st.session_state.pop("result", None)
            else:
                with status:
                    for step in _items(state, "execution_log"):
                        st.text(f"✓ {step}")
                    for error in _items(state, "errors"):
                        st.text(f"⚠️ {error}")
                has_errors = bool(_items(state, "errors"))
                prefix = "Research finished with errors" if has_errors else "Research complete"
                status.update(
                    label=f"{prefix} · {len(_items(state, 'sources'))} sources · "
                    f"{len(_items(state, 'verified_claims'))} claims",
                    state="error" if has_errors else "complete",
                )
                st.session_state["result"] = state
        else:
            st.warning("Enter a research question.")

    if "result" in st.session_state:
        result = st.session_state["result"]
        strip.html(pipeline_strip_html(_items(result, "execution_log")))
        if is_synthetic(result):
            subtitle.caption("Foundation demo. These results use synthetic evidence.")
        render_results(result)


if __name__ == "__main__":
    main()
