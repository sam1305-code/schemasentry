# Evaluation

## Leakage audit

Production modules do not read `evaluation/ground_truth.json` or `benchmark_cases.json`. Only
`backend/app/evaluation/run.py` loads labels. The original perfect impact F1 was methodological rather
than a file-import leak: explicit dependency contracts and broad graph-ancestor labels encoded nearly
the same answer. The revised engine combines independent evidence and can reject configured/doc-only
edges when payloads or compatibility code contradict them.

## Benchmark design

The evaluation contains 50 isolated normalized cases: 30 standard, 10 ambiguous, and 10 adversarial.
Each category is split across train/dev/test-style partitions. Cases include nested properties, arrays,
response codes, parameter renames, replacement endpoints, consumer subsets, stale documents,
undocumented imports, transitive events, compatibility adapters, cycles, malformed refs, misleading
text, and prompt injection. The original 20 repository diffs remain as an integration benchmark.

Labels are used only after analysis to score output. `evaluation/results.json` is generated, not copied
into runtime state.

## Retrieval protocol

Each case identifies one independently relevant source document. Queries combine source service,
endpoint, field, downstream services where available, and change type. The retriever attaches service,
artifact, and version metadata; combines TF-IDF with exact phrase and metadata boosts; returns parent
context around precise chunks; and deduplicates by source. Metrics are Hit@1/3/5 and MRR.

The implementation intentionally calls itself lexical hybrid, not semantic embeddings: the embedding
model is `none`. This avoids implying vector inference that is not present.

## Latency protocol

Three warm local runs are measured. Results separately report deterministic diff, dependency inference,
retrieval, LLM, and median full graph latency. `llm_ms` is zero because the measured run has no external
provider. Therefore this is **deterministic/local pipeline latency**, not GenAI inference latency.

## Coverage and interpretation

Run `pytest backend/tests --cov=app --cov-report=term --cov-report=json:evaluation/coverage.json`.
Perfect metrics on the original 20 diffs must not be generalized: they were co-designed examples.
The held-out test-style cases and revised impacted-service score are more informative. Real-world cases
are exploratory and have no claimed complete ground truth.

