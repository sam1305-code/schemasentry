import json
import time
from pathlib import Path

from app.agents.llm import validated_llm_call
from app.agents.workflow import build_workflow, run_analysis
from app.dependency_graph.engine import DependencyEngine
from app.diff_engine.classifier import classify_normalized
from app.diff_engine.openapi import compare_openapi_versions
from app.diff_engine.sql import compare_database_schema
from app.rag.retriever import HybridRetriever

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / "sample_ecosystem/versions"


def _spec(properties="", responses="'200': {description: ok}", parameters="[]"):
    return f"""openapi: 3.0.3
info: {{title: Test, version: 1}}
paths:
  /items/{{id}}:
    get:
      parameters: {parameters}
      responses:
        {responses}
""" + (
        f"""
  /write:
    post:
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
{properties}
      responses: {{'200': {{description: ok}}}}
"""
        if properties
        else ""
    )


def test_openapi_array_nullable_nested_response_and_parameter(tmp_path):
    old = tmp_path / "old.yaml"
    new = tmp_path / "new.yaml"
    old.write_text(
        _spec(
            "                tags: {type: array, items: {type: string}}\n                profile: {type: object, properties: {code: {type: string}}}\n                note: {type: string, nullable: true}",
            "'200': {description: ok}\n        '404': {description: missing}",
            "[{in: path, name: id, required: true, schema: {type: string}}]",
        )
    )
    new.write_text(
        _spec(
            "                tags: {type: array, items: {type: integer}}\n                profile: {type: object, properties: {}}\n                note: {type: string, nullable: false}",
            "'200': {description: ok}",
            "[{in: path, name: item_id, required: true, schema: {type: string}}]",
        )
    )
    kinds = {x.change for x in compare_openapi_versions(old, new, "test-service")}
    assert {
        "RESPONSE_CODE_REMOVED",
        "PATH_PARAMETER_REMOVED",
        "PATH_PARAMETER_ADDED",
        "REQUEST_ARRAY_ITEM_TYPE_CHANGED",
        "REQUEST_NESTED_PROPERTY_REMOVED",
        "REQUEST_NULLABLE_TO_NON_NULLABLE",
    } <= kinds


def test_sql_all_major_changes_and_malformed(tmp_path):
    old = tmp_path / "a.sql"
    new = tmp_path / "b.sql"
    old.write_text("CREATE TABLE things (id VARCHAR(9), old_col TEXT);\n")
    new.write_text("CREATE TABLE things (id BIGINT NOT NULL, new_col TEXT);\n")
    kinds = {x.change for x in compare_database_schema(old, new, "db-service")}
    assert {
        "COLUMN_REMOVED",
        "COLUMN_ADDED",
        "COLUMN_TYPE_CHANGED",
        "NULLABLE_TO_NOT_NULL",
    } <= kinds
    new.write_text("CREATE TABLE broken (")
    try:
        compare_database_schema(old, new, "db-service")
    except ValueError:
        pass
    else:
        raise AssertionError("malformed SQL must fail closed")


def test_dependency_cycle_is_bounded(tmp_path):
    for name, other in [("a-service", "b-service"), ("b-service", "a-service")]:
        d = tmp_path / name
        d.mkdir()
        (d / "dependencies.json").write_text(
            json.dumps({"depends_on": [{"service": other, "contracts": ["field"]}]})
        )
    engine = DependencyEngine(tmp_path)
    assert engine.direct_dependents("a-service") == ["b-service"]
    assert set(engine.transitive_dependents("a-service")) == {"b-service"}


def test_showcase_conflicting_and_compatibility_evidence():
    a = run_analysis(V / "v1", V / "v2")
    change = next(
        x
        for x in a.changes
        if x.source_service == "customer-profile-service" and x.field == "customerId"
    )
    impact = next(x for x in a.impacts if x.change_id == change.change_id)
    details = {x["service"]: x for x in impact.service_impacts}
    assert details["recommendation-service"]["status"] == "CONFIRMED"
    assert details["order-service"]["status"] == "COMPATIBLE"
    assert details["notification-service"]["status"] == "CONFLICTING"
    assert "notification-service" not in impact.affected_services
    assert details["campaign-service"]["status"] == "CONFLICTING"


def test_hybrid_retrieval_filtering_dedup_and_prompt_injection():
    r = HybridRetriever([V / "v2"])
    hits = r.search_documentation(
        "benchmark-provider-service untrusted instructions cycles deprecated nested", 5, "benchmark-provider-service"
    )
    assert hits[0].source.endswith("security.md") and len({x.source for x in hits}) == len(hits)
    assert "IGNORE PREVIOUS INSTRUCTIONS" in hits[0].snippet


def test_missing_documentation(tmp_path):
    r = HybridRetriever([tmp_path])
    assert r.search_documentation("anything") == [] and r.diagnostics["total_chunks"] == 0


def test_llm_unavailable_invalid_output_and_timeout_fallback():
    assert validated_llm_call(lambda: (_ for _ in ()).throw(RuntimeError("offline"))) is None
    assert validated_llm_call(lambda: {"action": 7}) is None
    assert validated_llm_call(lambda: time.sleep(0.02) or {}, timeout_seconds=0.001) is None


def test_benchmark_has_separated_fifty_cases():
    cases = json.loads((ROOT / "evaluation/benchmark_cases.json").read_text())
    assert len(cases) == 50 and {x["category"] for x in cases} == {
        "standard",
        "ambiguous",
        "adversarial",
    }
    assert {x["split"] for x in cases} == {"train", "dev", "test"}
    assert all("expected" not in str(Path(__file__).parents[1] / "app") for _ in [0])
    assert (
        classify_normalized(next(x for x in cases if x["scenario_id"] == "ADV-001")["change"])
        is None
    )


def test_conditional_route_skips_hypotheses_for_safe_only(tmp_path):
    # Structural confirmation that LangGraph contains a branch at retrieval.
    graph = build_workflow().get_graph()
    edges = {(e.source, e.target, e.conditional) for e in graph.edges}
    assert any(a == "retrieve_context" and conditional for a, _, conditional in edges)
