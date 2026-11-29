# Retrieval design

## V1 web RAG

Plan queries from the question, retrieve Tavily results, deduplicate by URL, and assign stable source IDs. Pass bounded excerpts and source metadata to analysis. Treat retrieved text as untrusted evidence. Record provider problems in state and carry evidence gaps into the report.

## V2 traditional RAG

Extract PDF text with page metadata, chunk it, compute embeddings, and search a per-run FAISS index. Add relevant document chunks first, then collect web evidence to corroborate findings or cover gaps. Document citations use filename and a one-based page number. Embedding support must be verified with the selected provider before implementation.

## V3 agentic RAG

After analysis, route back to retrieval only for actionable gaps with follow-up queries while `research_round == 0`. Set the round to 1 for that additional pass, retain existing source IDs, and repeat analysis before synthesis. A second pass always proceeds to synthesis.
