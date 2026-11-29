# Shared research state

All keys are required in the full state. Nodes take a read-only `ResearchState` and return a `StateUpdate` containing only their changed fields. LangGraph replaces the value of each returned field. To append to a list such as `execution_log`, return the existing entries plus new entries. Preserve the input `question` verbatim.

## Interfaces

| Module and function | Updates |
|---|---|
| `agents.research.research(state: ResearchState) -> StateUpdate` | Search queries and sources |
| `agents.verify.verify(state: ResearchState) -> StateUpdate` | Verified claims, contradictions, and research gaps |
| `agents.insights.generate_insights(state: ResearchState) -> StateUpdate` | Insights |
| `agents.report.build_report(state: ResearchState) -> StateUpdate` | Report |
| `graph.run_research(question: str) -> dict` | Full state. Raises `ValueError` on blank input. |

Nodes may update `execution_log` and `errors` while retaining prior entries. Initialize `research_round` to 0. Optional V3 may set it to 1 when starting the additional pass and use `follow_up_queries` to carry targeted queries.

## Citation and source rules

Assign unique source IDs sequentially as `S1`, `S2`, and so on. Preserve assigned IDs across research passes. Use `[S1]` and `[S2]` in report Markdown. Every cited ID in the report, claims, or insights must exist in `sources`. Claims marked supported or contradicted require at least one source. Unverified claims may carry an empty ID list.

Web sources include a URL and use null for document fields. Document sources include a filename and may include a one-based page number. Their URL may be null.

See [sample_state.json](fixtures/sample_state.json) for a complete example using synthetic web sources. An example document source is `{"source_id":"S4","source_type":"document","title":"Pilot report","url":null,"filename":"pilot.pdf","page_number":2,"content":"Pilot terms apply to the EU region."}`.

## JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "question", "search_queries", "sources", "verified_claims",
    "contradictions", "research_gaps", "insights", "report",
    "research_round", "follow_up_queries", "execution_log", "errors"
  ],
  "properties": {
    "question": {"type": "string"},
    "search_queries": {"$ref": "#/$defs/strings"},
    "sources": {"type": "array", "items": {"$ref": "#/$defs/source"}},
    "verified_claims": {"type": "array", "items": {"$ref": "#/$defs/claim"}},
    "contradictions": {"$ref": "#/$defs/strings"},
    "research_gaps": {"$ref": "#/$defs/strings"},
    "insights": {"type": "array", "items": {"$ref": "#/$defs/insight"}},
    "report": {"type": "string"},
    "research_round": {"type": "integer", "minimum": 0, "maximum": 1},
    "follow_up_queries": {"$ref": "#/$defs/strings"},
    "execution_log": {"$ref": "#/$defs/strings"},
    "errors": {"$ref": "#/$defs/strings"}
  },
  "$defs": {
    "strings": {"type": "array", "items": {"type": "string"}},
    "sourceId": {"type": "string", "pattern": "^S[1-9][0-9]*$"},
    "sourceIds": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/sourceId"}},
    "source": {
      "type": "object",
      "additionalProperties": false,
      "required": ["source_id", "source_type", "title", "url", "filename", "page_number", "content"],
      "properties": {
        "source_id": {"$ref": "#/$defs/sourceId"},
        "source_type": {"enum": ["web", "document"]},
        "title": {"type": "string"},
        "url": {"type": ["string", "null"]},
        "filename": {"type": ["string", "null"]},
        "page_number": {"type": ["integer", "null"], "minimum": 1},
        "content": {"type": "string"}
      },
      "if": {"properties": {"source_type": {"const": "web"}}},
      "then": {"properties": {"url": {"type": "string", "minLength": 1}, "filename": {"type": "null"}, "page_number": {"type": "null"}}},
      "else": {"properties": {"filename": {"type": "string", "minLength": 1}}}
    },
    "claim": {
      "type": "object",
      "additionalProperties": false,
      "required": ["claim", "source_ids", "status"],
      "properties": {
        "claim": {"type": "string"},
        "source_ids": {"$ref": "#/$defs/sourceIds"},
        "status": {"enum": ["supported", "contradicted", "unverified"]}
      },
      "if": {"properties": {"status": {"enum": ["supported", "contradicted"]}}},
      "then": {"properties": {"source_ids": {"minItems": 1}}}
    },
    "insight": {
      "type": "object",
      "additionalProperties": false,
      "required": ["finding", "source_ids"],
      "properties": {
        "finding": {"type": "string"},
        "source_ids": {"$ref": "#/$defs/sourceIds"}
      }
    }
  }
}
```
