from agents import load_sample_state
from state import ResearchState, StateUpdate


def verify(state: ResearchState) -> StateUpdate:
    sample = load_sample_state()
    return {
        "verified_claims": sample["verified_claims"],
        "contradictions": sample["contradictions"],
        "research_gaps": sample["research_gaps"],
        "execution_log": [*state["execution_log"], "verify"],
    }
