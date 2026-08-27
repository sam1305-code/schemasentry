# SchemaSentry final credibility audit

The original implementation had no direct ground-truth import in runtime code, but its perfect impact
score was methodologically circular: explicit dependency contracts and broad ancestor-based labels
encoded nearly the same answer. Retrieval Hit@5 0.35 was a README-presence proxy, the graph was linear,
validation was a no-op, latency excluded real model inference, and six tests were insufficient.

The revised project adds a 50-case split benchmark, confidence-weighted multi-source dependency
inference, compatibility and conflict handling, metadata-aware hybrid retrieval, conditional LangGraph
routing, structured execution traces, provider fallbacks, 15 tests with 94% backend coverage, a difficult
showcase, and three exploratory Swagger Petstore comparisons.

Final measured results are stored in `evaluation/results.json`: held-out test-style classification F1
0.8571; impacted-service F1 0.7186; retrieval Hit@1 0.80, Hit@3 0.80, Hit@5 1.00, MRR 0.85; median
deterministic/local full graph 44.33 ms; external LLM latency 0 ms because no model was invoked.

See the project-root README and `docs/{architecture,evaluation,demo_walkthrough,real_world_case_studies}.md`.
