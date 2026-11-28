from agents import load_sample_state
from state import ResearchState, StateUpdate


def research(state: ResearchState) -> StateUpdate:
    sample = load_sample_state()
    return {
        "search_queries": sample["search_queries"],
        "sources": sample["sources"],
        "execution_log": [*state["execution_log"], "research"],
    }
