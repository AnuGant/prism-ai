from langgraph.graph import END, START, StateGraph

from agents.insights import generate_insights
from agents.report import build_report
from agents.research import demo_research
from agents.verify import demo_verify
from state import ResearchState, initial_state


def _compile_graph():
    workflow = StateGraph(ResearchState)
    workflow.add_node("research", demo_research)
    workflow.add_node("verify", demo_verify)
    workflow.add_node("insights", generate_insights)
    workflow.add_node("build_report", build_report)
    workflow.add_edge(START, "research")
    workflow.add_edge("research", "verify")
    workflow.add_edge("verify", "insights")
    workflow.add_edge("insights", "build_report")
    workflow.add_edge("build_report", END)
    return workflow.compile()


_graph = _compile_graph()


def run_research(question: str) -> dict:
    if not question.strip():
        raise ValueError("Enter a research question.")
    return _graph.invoke(initial_state(question))
