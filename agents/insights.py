from agents import load_sample_state
from state import ResearchState, StateUpdate


def generate_insights(state: ResearchState) -> StateUpdate:
    return {
        "insights": load_sample_state()["insights"],
        "execution_log": [*state["execution_log"], "insights"],
    }
