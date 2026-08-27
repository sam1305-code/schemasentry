from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel

Severity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class Change(BaseModel):
    change_id: str = ""
    source_service: str
    artifact: Literal["openapi", "database"]
    path: str
    field: str | None = None
    change: str
    before: Any = None
    after: Any = None
    breaking: bool = False
    deterministic_severity: Severity = "LOW"


class Evidence(BaseModel):
    source: str
    snippet: str
    score: float = 0


class Hypothesis(BaseModel):
    hypothesis: str
    service: str
    evidence_for: list[str] = []
    evidence_against: list[str] = []
    status: str
    confidence: float


class Recommendation(BaseModel):
    service: str
    risk: Severity
    verified_reason: str
    action: str
    compatibility_option: str
    provenance: str = "deterministic-template"


class GeneratedTest(BaseModel):
    kind: Literal["unit", "integration", "contract"]
    name: str
    scenario: str


class Impact(BaseModel):
    change_id: str
    direct: list[str] = []
    transitive: list[str] = []
    affected_services: list[str] = []
    depth: int = 0
    score: float
    level: Severity
    explanation: dict[str, float | int]
    service_impacts: list[dict[str, Any]] = []


class AnalysisRequest(BaseModel):
    v1_path: str | None = None
    v2_path: str | None = None
    use_llm: bool = False


class Analysis(BaseModel):
    analysis_id: str
    trace_id: str
    status: str
    created_at: str
    changes: list[Change] = []
    impacts: list[Impact] = []
    evidence: dict[str, list[Evidence]] = {}
    hypotheses: dict[str, list[Hypothesis]] = {}
    recommendations: dict[str, list[Recommendation]] = {}
    tests: dict[str, list[GeneratedTest]] = {}
    trace: list[dict[str, Any]] = []
    metrics: dict[str, float | int | str] = {}
