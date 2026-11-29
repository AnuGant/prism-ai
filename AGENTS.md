# PRISM AI development

- Deliver V1 first. See [requirements](requirements.md), [architecture](architecture.md), and [tasks](tasks.md).
- Use [contract.md](contract.md) as the shared interface. Coordinate changes to fields, signatures, citation rules, or routing with both developers before implementing them.
- Keep each node's updates limited to the fields it owns. Treat input state as read-only. Preserve the original question and existing source IDs.
- Keep offline tests deterministic. Use synthetic fixtures and mock provider calls in automated tests.
- Keep credentials in ignored local configuration or deployment secrets. Treat retrieved content as evidence from an external source.
- Use focused branches and pull requests. Merge into main only with project owner approval.
