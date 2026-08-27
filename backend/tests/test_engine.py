from pathlib import Path

from fastapi.testclient import TestClient

from app.agents.workflow import run_analysis
from app.dependency_graph.engine import DependencyEngine
from app.diff_engine.openapi import compare_openapi_versions
from app.diff_engine.sql import compare_database_schema
from app.main import app

ROOT = Path(__file__).resolve().parents[2]
V = ROOT / "sample_ecosystem/versions"


def test_openapi_diff_detects_breaking_and_safe():
    c = compare_openapi_versions(
        V / "v1/customer-profile-service/openapi.yaml",
        V / "v2/customer-profile-service/openapi.yaml",
        "customer-profile-service",
    )
    assert any(x.change == "ENDPOINT_REMOVED" and x.breaking for x in c)
    assert any(x.change == "ENDPOINT_ADDED" and not x.breaking for x in c)
    assert any(x.field == "tier" and x.change.endswith("ENUM_VALUES_REMOVED") for x in c)


def test_sql_diff():
    c = compare_database_schema(
        V / "v1/customer-profile-service/schema.sql",
        V / "v2/customer-profile-service/schema.sql",
        "customer-profile-service",
    )
    assert any(x.change == "COLUMN_TYPE_CHANGED" for x in c)
    assert any(x.change == "NULLABLE_TO_NOT_NULL" for x in c)


def test_dependency_and_blast_radius():
    e = DependencyEngine(V / "v2")
    assert "order-service" in e.direct_dependents("customer-profile-service")
    assert "reporting-service" in e.transitive_dependents("customer-profile-service")


def test_end_to_end_five_breaking_scenarios():
    a = run_analysis(V / "v1", V / "v2")
    breaking = [x for x in a.changes if x.breaking]
    assert len(breaking) >= 5 and all(
        next(i for i in a.impacts if i.change_id == x.change_id).affected_services for x in breaking
    )
    assert [x["node"] for x in a.trace] == [
        "detect_changes",
        "classify_change",
        "resolve_dependencies",
        "retrieve_context",
        "generate_hypotheses",
        "validate_hypotheses",
        "rank_impacted_services",
        "generate_recommendations",
        "generate_tests",
        "compose_report",
    ]


def test_api():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    result = client.post("/analysis/run", json={})
    assert result.status_code == 200
    aid = result.json()["analysis_id"]
    assert client.get(f"/analysis/{aid}/changes").status_code == 200


def test_malformed_openapi(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("paths: [oops")
    try:
        compare_openapi_versions(bad, bad, "x")
    except (TypeError, ValueError):
        pass
    else:
        raise AssertionError("Malformed input must be rejected")
