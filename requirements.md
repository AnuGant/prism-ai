# Requirements and acceptance

PRISM AI answers general research questions and produces decision briefs. The hackathon demo evaluates enterprise AI platforms against criteria supplied by the user.

| Priority | Scope | Acceptance |
|---|---|---|
| V1 mandatory | Streamlit question entry, Tavily web retrieval, four sequential LangGraph agents, evidence-backed report | A user submits a question, receives a report with trade-offs and research gaps, and can resolve every citation to a retrieved source. Provider errors and missing evidence are visible. |
| V2 optional | PDF upload, embedding retrieval with FAISS, document-first retrieval followed by web research | A PDF contributes relevant chunks with filename and page citations. The web-only workflow still works. |
| V3 optional | One additional research cycle for evidence gaps | A targeted second pass can run once, then the workflow produces a report with remaining gaps. |

The foundation milestone runs the same four-node sequence using clearly labeled synthetic data and zero provider credentials. Live acceptance comes after the foundation handoff.
