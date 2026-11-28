from agents import load_sample_state
from state import ResearchState, StateUpdate


def build_report(state: ResearchState) -> StateUpdate:
    return {
        "report": load_sample_state()["report"],
        "execution_log": [*state["execution_log"], "report"],
    }
