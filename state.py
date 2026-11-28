from typing import Literal, TypedDict


class Source(TypedDict):
    source_id: str
    source_type: Literal["web", "document"]
    title: str
    url: str | None
    filename: str | None
    page_number: int | None
    content: str


class Claim(TypedDict):
    claim: str
    source_ids: list[str]
    status: Literal["supported", "contradicted", "unverified"]


class Insight(TypedDict):
    finding: str
    source_ids: list[str]


class ResearchState(TypedDict):
    question: str
    search_queries: list[str]
    sources: list[Source]
    verified_claims: list[Claim]
    contradictions: list[str]
    research_gaps: list[str]
    insights: list[Insight]
    report: str
    research_round: int
    follow_up_queries: list[str]
    execution_log: list[str]
    errors: list[str]


class StateUpdate(TypedDict, total=False):
    search_queries: list[str]
    sources: list[Source]
    verified_claims: list[Claim]
    contradictions: list[str]
    research_gaps: list[str]
    insights: list[Insight]
    report: str
    research_round: int
    follow_up_queries: list[str]
    execution_log: list[str]
    errors: list[str]


def initial_state(question: str) -> ResearchState:
    return {
        "question": question,
        "search_queries": [],
        "sources": [],
        "verified_claims": [],
        "contradictions": [],
        "research_gaps": [],
        "insights": [],
        "report": "",
        "research_round": 0,
        "follow_up_queries": [],
        "execution_log": [],
        "errors": [],
    }
