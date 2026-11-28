from langgraph.graph import END, START, StateGraph

from agents.insights import generate_insights
from agents.report import build_report
from agents.research import demo_research, research
from agents.verify import demo_verify, verify
from config import load_settings
from state import ResearchState, initial_state


def live_research_configured() -> bool:
    settings = load_settings()
    return bool(settings.tavily_api_key or settings.openai_api_key)


def _compile_graph(*, live: bool):
    workflow = StateGraph(ResearchState)
    workflow.add_node("research", research if live else demo_research)
    workflow.add_node("verify", verify if live else demo_verify)
    workflow.add_node("insights", generate_insights)
    workflow.add_node("build_report", build_report)
    workflow.add_edge(START, "research")
    workflow.add_edge("research", "verify")
    workflow.add_edge("verify", "insights")
    workflow.add_edge("insights", "build_report")
    workflow.add_edge("build_report", END)
    return workflow.compile()


_demo_graph = _compile_graph(live=False)
_live_graph = _compile_graph(live=True)


def run_research(question: str) -> dict:
    if not question.strip():
        raise ValueError("Enter a research question.")
    workflow = _live_graph if live_research_configured() else _demo_graph
    return workflow.invoke(initial_state(question))
