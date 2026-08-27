# SchemaSentry

**Agentic API & Data Contract Change Intelligence Platform**

SchemaSentry compares two versions of a microservice ecosystem, detects contract changes without an
LLM, computes downstream blast radius, retrieves supporting engineering documentation, validates
impact hypotheses, and proposes migrations and regression tests. It is an engineering investigation
system—not a chatbot—and remains useful with no API key.

> The included ecosystem is a realistic **synthetic benchmark**. No production usage or impact is claimed.

## Why it exists

A locally small change—renaming `customerId`, narrowing an enum, or making a database column
non-null—can break distant consumers. Pull-request diffs show *what* moved, but usually not which
services depend on it, why they are exposed, or how to migrate them. SchemaSentry joins deterministic
contract analysis with graph traversal, local retrieval, and a constrained reasoning workflow.

## Architecture

```mermaid
flowchart LR
  V["Versioned ecosystem\nOpenAPI · SQL · metadata"] --> D["Deterministic diff engines"]
  D --> G["LangGraph investigation"]
  M["config · clients · payloads · docs"] --> B["Confidence-weighted dependency inference"] --> G
  R["README · specs · architecture notes"] --> X["Metadata-aware hybrid retrieval"] --> G
  G --> A["FastAPI + Pydantic"] --> U["React investigation dashboard"]
  G --> E["Evaluation + structured trace"]
  L["Optional LLM provider"] -. enrichment only .-> G
```

The deterministic layer owns discovery, breaking-change rules, dependency traversal, usage
confidence, and severity. Retrieval contributes cited source snippets. The optional provider boundary
is reserved for wording and recommendation enrichment; it never discovers diffs or invents severity.
The shipped offline path deliberately labels recommendations `deterministic-template`.

## Agent workflow

```mermaid
flowchart TD
  A[detect_changes] --> B[classify_change] --> C[resolve_dependencies]
  C --> D[retrieve_context] --> E[generate_hypotheses]
  E --> F[validate_hypotheses] --> G[rank_impacted_services]
  G --> H[generate_recommendations] --> I[generate_tests] --> J[compose_report]
```

This is one bounded LangGraph, not a collection of pretend agents. Every deterministic tool call and
node transition appears in the analysis trace with input summary, tool result, routing decision, and latency.
Routing is conditional: safe-only analyses skip hypothesis generation. Retrieved documents are treated
as untrusted data; there is no shell or SQL execution tool and all public structures are Pydantic models.

## Transparent blast-radius scoring

```mermaid
flowchart LR
  C[Contract change] --> S[Severity weight]
  C --> U[Contract usage confidence]
  D[Directed dependency graph] --> N[Direct + transitive consumers]
  D --> P[Maximum path depth]
  D --> K[Critical-service exposure]
  S & U & N & P & K --> R[0–100 score] --> L[LOW · MEDIUM · HIGH · CRITICAL]
```

The capped score is `15×severity + 8×direct + 4×transitive + 3×depth + 8×usage confidence
+ 7×critical consumers`. Thresholds are 30/55/80. The API returns each component so a reviewer can
audit the classification.

## Synthetic ecosystem

`sample_ecosystem/versions/{v1,v2}` models eleven services: customer profile, recommendation, order,
payment, notification, loyalty, analytics, identity, campaign, reporting, and an isolated benchmark provider. Their dependency files
are only one evidence source; generated clients, payloads, configuration, and documentation also infer
consumer→provider edges with explicit confidence weights. The versions contain 20 controlled
changes spanning endpoint removal/addition, required and removed properties, enum narrowing/widening,
table replacement, column removal/addition, type conversion, and nullability tightening.

`evaluation/ground_truth.json` records expected classification, severity, affected services, and
rationale for the repository scenarios. A separate `benchmark_cases.json` contains 30 standard,
10 ambiguous, and 10 adversarial normalized cases with train/dev/test-style separation. Neither label
file is read by production analysis modules.

## Run locally

```bash
cp .env.example .env
docker compose up --build
```

Open the dashboard at `http://localhost:5173` and API documentation at
`http://localhost:8000/docs`. No LLM key is needed. To run without Docker:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e 'backend[dev]'
uvicorn app.main:app --app-dir backend --reload
# another terminal
cd frontend && npm install && npm run dev
```

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Readiness and offline mode |
| `POST` | `/analysis/run` | Run the complete graph |
| `GET` | `/analysis/{id}` | Investigation, evidence, trace, metrics |
| `GET` | `/analysis/{id}/changes` | Normalized deterministic changes |
| `GET` | `/analysis/{id}/blast-radius` | Scores and affected services |
| `GET` | `/analysis/{id}/recommendations` | Per-consumer migration actions |
| `GET` | `/analysis/{id}/tests` | Unit/integration/contract candidates |
| `GET` | `/services[/{name}]` | Service inventory/details |
| `GET` | `/graph/dependencies` | Graph nodes and edges |

## Results

### Controlled synthetic benchmark

Generated by `backend/app/evaluation/run.py` on the current machine:

| Measure | Result |
|---|---:|
| Normalized held-out test-style cases | 11 scored cases |
| Held-out accuracy / F1 | 0.8182 / 0.8571 |
| Original repository change classification F1 | 1.0000 |
| Impacted-service precision / recall / F1 | 0.8000 / 0.6522 / 0.7186 |
| Retrieval Hit@1 / Hit@3 / Hit@5 / MRR | 0.8000 / 0.8000 / 1.0000 / 0.8500 |
| Backend tests / coverage | 15 passed / 94% |
| Median deterministic/local full graph | 44.33 ms |
| External LLM latency | 0 ms—not invoked |

The original 1.00 repository classification result is retained but explicitly scoped: those 20 cases
were co-designed with the parsers and are not an independent generalization result. The less-perfect
held-out and impact metrics are more credible indicators of current limitations. The former retrieval
proxy was Hit@5 0.35; the relevance-labeled metadata/hybrid evaluation now measures Hit@5 1.00 over
50 cases. This small controlled corpus remains easier than production documentation.

### Real-World Case Studies

Exploratory comparisons against Apache-2.0 Swagger Petstore tags found 0 supported changes between
v3 1.0.7 and 1.0.9, and 28 surface differences between the v3 1.0.9 resource spec and the v3.1
code-first example. These have no asserted complete ground truth and are not included in benchmark
precision/recall. See [case-study details](docs/real_world_case_studies.md).

### Deterministic capabilities

OpenAPI/SQL structural diffing, breaking rules, multi-source dependency inference, cycle-bounded
transitive traversal, compatibility/conflict validation, and explainable blast-radius scoring.

### AI capabilities

Metadata-aware RAG with cited parent context, evidence-grounded hypothesis workflow, recommendation
generation, and regression-test proposals. The measured default is an offline deterministic fallback;
no claim of model inference is made when `LLM_PROVIDER=none`.

## Evaluation and tests

```bash
pytest backend/tests
PYTHONPATH=backend python -m app.evaluation.run .
```

The evaluator measures per-split classification, impacted-service metrics, Hit@1/3/5, MRR, tool calls,
and separated local latency. It writes `evaluation/results.json`. Tests cover nested/array/nullable and
response/parameter OpenAPI changes, SQL, transitive cycles, compatibility and conflicting evidence,
retrieval filtering/deduplication, prompt injection, missing docs, provider failures, invalid structured
output, timeout fallback, graph routing, and API routes. CI runs Ruff, pytest, evaluation, and frontend build.

## Repository map

```text
backend/app/{agents,diff_engine,dependency_graph,rag,evaluation}
backend/tests/             parser, graph, API and end-to-end tests
frontend/                  Vite + React + TypeScript dashboard
sample_ecosystem/          versioned eleven-service synthetic benchmark
evaluation/                isolated labels, 50 cases, coverage and measured results
docs/                      architecture, evaluation, demo and case studies
```

## Guardrails and limitations

- Analysis is read-only; generated tests are proposals and never modify service repositories.
- Input is parsed through fixed YAML/SQL readers; malformed specs fail with bounded errors.
- The graph has a hard recursion limit and exposes only typed, deterministic tools.
- The compact SQL parser targets the benchmark's `CREATE TABLE` dialect; production adoption should
  use dialect-aware AST parsing and migration-history semantics.
- Dependency inference is incomplete: dynamic calls, runtime routing, reflection, and repositories not
  present in the scan can produce false negatives; shared names can produce false positives.
- Documentation may be stale or misleading. Conflicts are surfaced, but static evidence cannot always
  establish which artifact is authoritative.
- Retrieval is lexical hybrid, not embedding-based semantic search. Its 50-case result is corpus-specific,
  and errors remain likely with paraphrases or sparse metadata.
- Any future LLM enrichment can hallucinate. Structured validation and citations reduce—not eliminate—risk.
- The synthetic benchmark is small, partly co-designed with the rules, and not representative of every
  OpenAPI dialect, SQL dialect, compatibility policy, or enterprise topology.
- Analysis storage is process-local for the portfolio build. A production deployment should add a
  durable SQL store, job queue, authentication, repository adapters, tracing export, timeouts at the
  worker boundary, and provider-specific structured-output clients.
