# Architecture

```mermaid
flowchart LR
    UI["Streamlit · research question"] --> R["Contextual Retriever"]
    R --> V["Critical Analysis"]
    V --> I["Insight Generation"]
    I --> B["Report Builder"]
    B --> O["Streamlit · report and sources"]
```

Streamlit calls `graph.run_research(question)`. LangGraph passes one shared state through four nodes. Each node returns only its updates.

| Node | Role |
|---|---|
| Contextual Retriever | Produces queries and collects evidence with stable source IDs. |
| Critical Analysis | Classifies claims, identifies contradictory evidence, and records gaps. |
| Insight Generation | Turns evidence into decision-relevant findings and trade-offs. |
| Report Builder | Writes Markdown with recommendations, caveats, and source citations. |

V1 obtains evidence from Tavily. V2 adds document evidence to the same source list. V3 can route back to retrieval before final synthesis. The foundation uses fixture data in all nodes.
