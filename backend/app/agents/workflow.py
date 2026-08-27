from __future__ import annotations

import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.dependency_graph.engine import DependencyEngine
from app.diff_engine.openapi import compare_openapi_versions
from app.diff_engine.sql import compare_database_schema
from app.models import Analysis, GeneratedTest, Hypothesis, Recommendation
from app.rag.retriever import LocalRetriever


class GraphState(TypedDict, total=False):
    v1: Path
    v2: Path
    changes: list
    impacts: list
    evidence: dict
    hypotheses: dict
    recommendations: dict
    tests: dict
    trace: list
    timings: dict
    engine: DependencyEngine


def _record(state, node, started, **extra):
    changes = state.get("changes", [])
    state.setdefault("trace", []).append(
        {
            "node": node,
            "status": "success",
            "input_summary": {
                "changes": len(changes),
                "breaking": sum(c.breaking for c in changes),
            },
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            **extra,
        }
    )
    return state


def build_workflow():
    def detect_changes(s):
        t = time.perf_counter()
        changes = []
        services = sorted(
            {p.name for p in s["v1"].iterdir() if p.is_dir()}
            | {p.name for p in s["v2"].iterdir() if p.is_dir()}
        )
        for service in services:
            for name, fn in (
                ("openapi.yaml", compare_openapi_versions),
                ("schema.sql", compare_database_schema),
            ):
                a, b = s["v1"] / service / name, s["v2"] / service / name
                if a.exists() and b.exists():
                    changes += fn(a, b, service)
        for i, c in enumerate(changes, 1):
            c.change_id = f"CHG-{i:03d}"
        s["changes"] = changes
        s.setdefault("timings", {})["deterministic_ms"] = (time.perf_counter() - t) * 1000
        return _record(s, "detect_changes", t, count=len(changes), tool="compare_versions")

    def classify(s):
        t = time.perf_counter()
        return _record(s, "classify_change", t, count=len(s["changes"]), tool="rule_classifier")

    def dependencies(s):
        t = time.perf_counter()
        engine = DependencyEngine(s["v2"])
        s["engine"] = engine
        s["timings"]["dependency_analysis_ms"] = (time.perf_counter() - t) * 1000
        return _record(
            s,
            "resolve_dependencies",
            t,
            nodes=len(engine.graph),
            tool="multi_source_dependency_inference",
            tool_result_summary=f"{len(engine.graph.edges)} inferred edges",
            next_node="retrieve_context",
        )

    def retrieve(s):
        t = time.perf_counter()
        retriever = LocalRetriever([s["v2"], s["v2"].parent.parent / "documentation"])
        evidence = {}
        rt = time.perf_counter()
        for c in s["changes"]:
            downstream = " ".join(s["engine"].direct_dependents(c.source_service))
            evidence[c.change_id] = retriever.search_documentation(
                f"{c.source_service} {downstream} {c.path} {c.field or ''} {c.change}",
                service=c.source_service,
            )
        s["evidence"] = evidence
        s["timings"]["retrieval_ms"] = (time.perf_counter() - rt) * 1000
        s["retrieval_diagnostics"] = retriever.diagnostics
        return _record(
            s,
            "retrieve_context",
            t,
            documents=retriever.document_count,
            tool="hybrid_metadata_retrieval",
            tool_result_summary=f"{len(retriever.chunks)} chunks searched",
            next_node="generate_hypotheses"
            if any(c.breaking for c in s["changes"])
            else "rank_impacted_services",
        )

    def hypotheses(s):
        t = time.perf_counter()
        out = {}
        for c in (x for x in s["changes"] if x.breaking):
            impact = s["engine"].impact(c)
            out[c.change_id] = [
                Hypothesis(
                    service=x,
                    hypothesis=f"{x} may fail because it consumes {c.source_service} contract {c.path}{'.' + c.field if c.field else ''}.",
                    evidence_for=[e.source for e in s["evidence"][c.change_id][:2]],
                    evidence_against=[],
                    status="INSUFFICIENT_EVIDENCE",
                    confidence=s["engine"].usage_confidence(x, c),
                )
                for x in impact.affected_services
            ]
        s["hypotheses"] = out
        return _record(
            s,
            "generate_hypotheses",
            t,
            count=sum(map(len, out.values())),
            tool="hypothesis_template",
            tool_result_summary=f"{sum(map(len, out.values()))} candidates",
            next_node="validate_hypotheses",
        )

    def validate(s):
        t = time.perf_counter()
        for c in s["changes"]:
            details = {x["service"]: x for x in s["engine"].impact(c).service_impacts}
            for h in s["hypotheses"].get(c.change_id, []):
                d = details.get(h.service, {})
                h.status = {
                    "CONFIRMED": "SUPPORTED",
                    "POSSIBLE": "PARTIALLY_SUPPORTED",
                    "COMPATIBLE": "REJECTED",
                    "CONFLICTING": "INSUFFICIENT_EVIDENCE",
                }.get(d.get("status"), "INSUFFICIENT_EVIDENCE")
                h.confidence = d.get("impact_confidence", h.confidence)
                h.evidence_for = [
                    x.get("source", "") for x in d.get("evidence", []) if x.get("weight", 0) >= 0.5
                ]
                h.evidence_against = [
                    x.get("source", "")
                    for x in d.get("evidence", [])
                    if "does_not_use" in str(x) or "supports_both" in str(x)
                ]
        return _record(
            s,
            "validate_hypotheses",
            t,
            tool="field_level_evidence_validator",
            tool_result_summary="statuses updated from evidence conflicts and compatibility markers",
            next_node="rank_impacted_services",
        )

    def rank(s):
        t = time.perf_counter()
        s["impacts"] = [s["engine"].impact(c) for c in s["changes"]]
        return _record(
            s,
            "rank_impacted_services",
            t,
            tool="blast_radius_formula",
            tool_result_summary=f"{sum(len(x.affected_services) for x in s['impacts'])} impact assertions",
            next_node="generate_recommendations",
        )

    def recommendations(s):
        t = time.perf_counter()
        out = {}
        for c, impact in zip(s["changes"], s["impacts"]):
            service_risk={x["service"]:x.get("risk",impact.level) for x in impact.service_impacts}
            out[c.change_id] = [
                Recommendation(
                    service=x,
                    risk=service_risk.get(x,impact.level),
                    verified_reason=f"Dependency graph links {x} to {c.source_service}; deterministic diff reports {c.change}.",
                    action=f"Update the {c.path} integration for {c.field or 'the changed contract'} and regenerate/validate client bindings.",
                    compatibility_option="Use an additive compatibility window or adapter before removing the old contract.",
                )
                for x in impact.affected_services
            ]
        s["recommendations"] = out
        s["timings"]["llm_ms"] = 0.0
        return _record(
            s,
            "generate_recommendations",
            t,
            provenance="deterministic-template",
            tool="offline_recommendation_generator",
            tool_result_summary="LLM unavailable/configured off; deterministic fallback used",
            next_node="generate_tests",
        )

    def tests(s):
        t = time.perf_counter()
        out = {}
        for c in s["changes"]:
            slug = re.sub(
                r"[^a-z0-9]+", "_", f"{c.source_service}_{c.field or c.path}_{c.change}".lower()
            ).strip("_")
            out[c.change_id] = [
                GeneratedTest(kind=k, name=f"test_{slug}_{k}", scenario=sc)
                for k, sc in [
                    ("unit", f"Validate local handling of {c.before!r} to {c.after!r}."),
                    ("integration", f"Call {c.source_service} {c.path} with the v2 contract."),
                    ("contract", f"Assert consumer/provider compatibility for {c.change}."),
                ]
            ]
        s["tests"] = out
        return _record(
            s,
            "generate_tests",
            t,
            count=sum(map(len, out.values())),
            tool="regression_test_template",
            tool_result_summary=f"{sum(map(len, out.values()))} test candidates",
            next_node="compose_report",
        )

    def compose(s):
        t = time.perf_counter()
        return _record(
            s, "compose_report", t, tool_result_summary="typed report composed", next_node="END"
        )

    graph = StateGraph(GraphState)
    nodes = [
        ("detect_changes", detect_changes),
        ("classify_change", classify),
        ("resolve_dependencies", dependencies),
        ("retrieve_context", retrieve),
        ("generate_hypotheses", hypotheses),
        ("validate_hypotheses", validate),
        ("rank_impacted_services", rank),
        ("generate_recommendations", recommendations),
        ("generate_tests", tests),
        ("compose_report", compose),
    ]
    for n, f in nodes:
        graph.add_node(n, f)
    graph.set_entry_point(nodes[0][0])
    graph.add_edge("detect_changes", "classify_change")
    graph.add_edge("classify_change", "resolve_dependencies")
    graph.add_edge("resolve_dependencies", "retrieve_context")
    graph.add_conditional_edges(
        "retrieve_context",
        lambda s: "breaking" if any(c.breaking for c in s["changes"]) else "safe",
        {"breaking": "generate_hypotheses", "safe": "rank_impacted_services"},
    )
    graph.add_edge("generate_hypotheses", "validate_hypotheses")
    graph.add_edge("validate_hypotheses", "rank_impacted_services")
    graph.add_edge("rank_impacted_services", "generate_recommendations")
    graph.add_edge("generate_recommendations", "generate_tests")
    graph.add_edge("generate_tests", "compose_report")
    graph.add_edge(nodes[-1][0], END)
    return graph.compile()


def run_analysis(v1: Path, v2: Path) -> Analysis:
    started = time.perf_counter()
    state = build_workflow().invoke(
        {"v1": v1, "v2": v2, "trace": [], "timings": {}}, {"recursion_limit": 20}
    )
    return Analysis(
        analysis_id=str(uuid.uuid4()),
        trace_id=str(uuid.uuid4()),
        status="completed",
        created_at=datetime.now(UTC).isoformat(),
        changes=state["changes"],
        impacts=state["impacts"],
        evidence=state["evidence"],
        hypotheses=state["hypotheses"],
        recommendations=state["recommendations"],
        tests=state["tests"],
        trace=state["trace"],
        metrics={
            **{k: round(v, 2) for k, v in state["timings"].items()},
            "end_to_end_ms": round((time.perf_counter() - started) * 1000, 2),
            "tool_calls": sum(1 for x in state["trace"] if "tool" in x),
            "pipeline_mode": "deterministic/local; no external LLM inference",
        },
    )
