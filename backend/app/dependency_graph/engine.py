from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

import networkx as nx

from app.models import Impact

CRITICAL = {"identity-service", "payment-service", "order-service"}
SOURCE_WEIGHT = {
    "explicit_config": 0.9,
    "client_usage": 0.9,
    "openapi_reference": 0.85,
    "sample_payload": 0.8,
    "configuration": 0.75,
    "readme": 0.55,
    "field_occurrence": 0.2,
}
TEXT_TYPES = {
    ".md": "readme",
    ".py": "client_usage",
    ".ts": "client_usage",
    ".json": "sample_payload",
    ".yaml": "configuration",
    ".yml": "configuration",
    ".txt": "field_occurrence",
}


class DependencyEngine:
    """Infers consumer→provider edges from independent evidence sources."""

    def __init__(self, version_path: Path):
        self.version_path = version_path
        self.graph = nx.DiGraph()
        self.edge_evidence = defaultdict(list)
        services = sorted(p.name for p in version_path.iterdir() if p.is_dir())
        self.graph.add_nodes_from(services)
        for consumer in services:
            folder = version_path / consumer
            dep = folder / "dependencies.json"
            if dep.exists():
                try:
                    data = json.loads(dep.read_text())
                except json.JSONDecodeError:
                    data = {}
                for item in data.get("depends_on", []):
                    provider = item.get("service")
                    if provider in services:
                        self._add(
                            consumer, provider, "explicit_config", dep, item.get("contracts", [])
                        )
            for file in folder.rglob("*"):
                if (
                    not file.is_file()
                    or file.name == "dependencies.json"
                    or file.suffix.lower() not in TEXT_TYPES
                ):
                    continue
                try:
                    text = file.read_text()
                except UnicodeDecodeError:
                    continue
                kind = TEXT_TYPES[file.suffix.lower()]
                for provider in services:
                    if provider == consumer:
                        continue
                    aliases = {
                        provider,
                        provider.removesuffix("-service").replace("-", "_"),
                        provider.removesuffix("-service").replace("-", " "),
                    }
                    if any(alias in text.lower() for alias in aliases):
                        self._add(consumer, provider, kind, file, self._contract_tokens(text))
        for (consumer, provider), evidence in self.edge_evidence.items():
            confidence = 1 - math_product(1 - SOURCE_WEIGHT[e["source_type"]] for e in evidence)
            self.graph.add_edge(
                consumer, provider, confidence=round(confidence, 3), evidence=evidence
            )

    @staticmethod
    def _contract_tokens(text):
        return sorted(set(re.findall(r"[/{}A-Za-z_][A-Za-z0-9_/{.-]{2,}", text)))[:80]

    def _add(self, c, p, kind, file, contracts):
        self.edge_evidence[(c, p)].append(
            {
                "source_type": kind,
                "source": str(file.relative_to(self.version_path)),
                "weight": SOURCE_WEIGHT[kind],
                "contracts": contracts,
            }
        )

    def direct_dependents(self, service):
        return sorted(self.graph.predecessors(service)) if service in self.graph else []

    def transitive_dependents(self, service):
        return sorted(nx.ancestors(self.graph, service)) if service in self.graph else []

    def _usage(self, consumer, change):
        edge = self.graph.get_edge_data(consumer, change.source_service, {})
        evidence = edge.get("evidence", [])
        field = (change.field or "").lower()
        path = change.path.lower()
        matches = []
        conflicts = []
        for item in evidence:
            hay = " ".join(item.get("contracts", [])).lower()
            if field and field in hay or path in hay:
                matches.append(item)
            if field and any(
                x in hay
                for x in [f"does_not_use_{field}", f"ignores_{field}", f"supports_both_{field}", f"stale_{field}"]
            ):
                conflicts.append(item)
        base = edge.get("confidence", 0)
        confidence = max([x["weight"] for x in matches], default=base * 0.45)
        compatible = any(
            "supports_both" in " ".join(x.get("contracts", [])).lower() for x in evidence
        )
        return confidence, matches or evidence, conflicts, compatible

    def usage_confidence(self, consumer, change):
        return self._usage(consumer, change)[0]

    def impact(self, change):
        direct = []
        detail = []
        for consumer in self.direct_dependents(change.source_service):
            conf, evidence, conflicts, compatible = self._usage(consumer, change)
            status = (
                "COMPATIBLE"
                if compatible
                else "CONFLICTING"
                if conflicts
                else "CONFIRMED"
                if conf >= 0.75
                else "POSSIBLE"
                if conf >= 0.4
                else "UNCONFIRMED"
            )
            effective = conf * 0.25 if compatible else conf * 0.6 if conflicts else conf
            detail.append(
                {
                    "service": consumer,
                    "impact_confidence": round(effective, 3),
                    "evidence": evidence + conflicts,
                    "direct_or_transitive": "direct",
                    "status": status,
                    "risk": "LOW" if compatible or effective < .3 else "MEDIUM" if conflicts or effective < .75 else "HIGH",
                }
            )
            if effective >= 0.4:
                direct.append(consumer)
        transitive = []
        for service in sorted(
            nx.ancestors(self.graph, change.source_service)
            - set(self.direct_dependents(change.source_service))
        ):
            try:
                path = nx.shortest_path(self.graph, service, change.source_service)
                conf = 1.0
            except nx.NetworkXNoPath:
                continue
            for a, b in pairwise(path):
                conf *= self.graph[a][b].get("confidence", 0.5) * 0.85
            detail.append(
                {
                    "service": service,
                    "impact_confidence": round(conf, 3),
                    "evidence": [
                        {
                            "source_type": "graph_path",
                            "source": " → ".join(path),
                            "weight": round(conf, 3),
                            "contracts": [],
                        }
                    ],
                    "direct_or_transitive": "transitive",
                    "status": "POSSIBLE" if conf >= 0.3 else "UNCONFIRMED",
                    "risk": "HIGH" if conf >= .7 else "MEDIUM" if conf >= .3 else "LOW",
                }
            )
            if conf >= 0.3:
                transitive.append(service)
        affected = sorted(set(direct + transitive)) if change.breaking else []
        depth = max(
            (nx.shortest_path_length(self.graph, s, change.source_service) for s in affected),
            default=0,
        )
        severity = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}[change.deterministic_severity]
        critical = sum(s in CRITICAL for s in affected)
        avg = sum(x["impact_confidence"] for x in detail) / max(len(detail), 1)
        score = min(
            100.0,
            severity * 15
            + len(direct) * 8
            + len(transitive) * 4
            + depth * 3
            + avg * 8
            + critical * 7,
        )
        level = (
            "CRITICAL"
            if score >= 80
            else "HIGH"
            if score >= 55
            else "MEDIUM"
            if score >= 30
            else "LOW"
        )
        return Impact(
            change_id=change.change_id,
            direct=direct,
            transitive=transitive,
            affected_services=affected,
            depth=depth,
            score=round(score, 1),
            level=level,
            explanation={
                "severity_weight": severity * 15,
                "direct_consumers": len(direct),
                "transitive_consumers": len(transitive),
                "max_depth": depth,
                "usage_confidence": round(avg, 3),
                "critical_consumers": critical,
            },
            service_impacts=detail,
        )

    def export(self):
        return {
            "nodes": [{"id": n, "critical": n in CRITICAL} for n in self.graph],
            "edges": [{"source": a, "target": b, **d} for a, b, d in self.graph.edges(data=True)],
        }


def math_product(values):
    result = 1
    for value in values:
        result *= value
    return result
