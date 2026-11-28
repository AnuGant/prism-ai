# Architecture decisions

| Decision | Rationale |
|---|---|
| Linear V1 LangGraph workflow | The four agents can be developed and tested independently with predictable execution order. |
| One JSON-compatible state with partial node updates | Backend and UI can work from the same fixture without a live provider. |
| Separate source IDs from citation display | The backend keeps stable references and the UI chooses how to display web and document sources. |
| Credential-free deterministic foundation | Both developers can test integration before selecting provider capabilities. |
| V2 PDF retrieval and V3 follow-up are optional | The five-to-six-hour window prioritizes a complete web-based demo. |

Both developers should approve changes to the contract, public signatures, citation format, graph routing, or ownership boundaries. Confirm the demo model and endpoint together after a live capability check. OpenRouter structured output and embedding support are unverified.
