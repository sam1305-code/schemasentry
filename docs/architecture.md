# Architecture

SchemaSentry separates facts from suggestions. OpenAPI and SQL parsers emit normalized changes;
ground-truth files are not imported by this runtime path. A multi-source dependency engine then scans
explicit configuration, generated client code, OpenAPI/config references, sample payloads, and README
text. Each source has a documented weight. Field-level evidence, conflict markers, and compatibility
adapters determine whether a service is confirmed, possible, conflicting, compatible, or unconfirmed.

```mermaid
flowchart LR
  V["v1 / v2 artifacts"] --> D["OpenAPI + SQL AST-like diffs"]
  C["config · clients · payloads · docs"] --> I["confidence-weighted inference"]
  D --> G["bounded LangGraph"]
  I --> G
  R["metadata-aware hybrid index"] --> G
  G --> P["typed report + execution trace"] --> A["FastAPI"] --> U["React UI"]
```

The graph conditionally skips hypothesis generation when an analysis contains only safe changes.
For breaking changes it generates candidate hypotheses, validates each against field-level dependency
evidence, ranks impact with an explainable formula, and produces migration/test templates. Provider
output passes a timeout boundary and Pydantic structured-output validation; failures use the offline
template. Documents are always untrusted data and cannot invoke tools.

Every trace event contains the node, input summary, invoked tool, tool-result summary, chosen next node,
and latency. The UI exposes the trace verbatim.

