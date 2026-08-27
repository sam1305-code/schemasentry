# Design decisions

SchemaSentry keeps contract discovery deterministic because reproducibility matters more than prose.
The graph organizes an investigation and makes validation observable. Consumer-to-provider edges make
`predecessors(provider)` the direct dependents; graph ancestors are transitive dependents. RAG is local,
citable, and prompt-injection resistant because text is never executed or interpreted as policy.

Recommendations contain a verified reason and explicit provenance. If an LLM adapter is added, its
output should remain a suggestion, validate against the existing Pydantic model, cite retrieved evidence,
and fall back to the deterministic template on timeout or validation failure.

