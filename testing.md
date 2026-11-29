# Testing

Run `python -m pytest -q` from the repository root with the virtual environment active. The offline suite checks the JSON contract, citation references, four-node order, state updates, report generation, and preservation of the question.

For live V1 acceptance, run the sample enterprise evaluation in Streamlit with configured providers. Check that claims and findings trace to relevant sources, contradictions and gaps remain visible, and a provider failure produces useful feedback. V2 must preserve PDF filename and page metadata. V3 must stop after at most one extra cycle.

Use synthetic fixtures or mocked providers for automated tests. Keep live service checks separate.
