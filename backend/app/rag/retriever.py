from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.models import Evidence

TOKEN = re.compile(r"[a-zA-Z][a-zA-Z0-9_./{}-]+")
SERVICE = re.compile(r"([a-z][a-z0-9-]+-service)")


@dataclass
class Chunk:
    source: str
    text: str
    service: str | None
    artifact_type: str
    version: str | None
    parent: str


class HybridRetriever:
    """Metadata-aware hybrid lexical retriever with source deduplication."""

    embedding_model = "none (offline lexical hybrid)"
    similarity_strategy = "weighted TF-IDF + exact metadata/phrase boosts"

    def __init__(self, roots: list[Path], chunk_size: int = 700, overlap: int = 120):
        self.chunks: list[Chunk] = []
        self.document_count = 0
        for root in roots:
            if not root.exists():
                continue
            for path in sorted(root.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in {
                    ".md",
                    ".yaml",
                    ".yml",
                    ".json",
                    ".sql",
                    ".py",
                    ".ts",
                    ".txt",
                }:
                    continue
                try:
                    text = path.read_text()
                except UnicodeDecodeError:
                    continue
                self.document_count += 1
                relative = str(path.relative_to(root.parent))
                service_match = SERVICE.search(relative)
                service = service_match.group(1) if service_match else None
                version = (
                    "v1" if "/v1/" in f"/{relative}" else "v2" if "/v2/" in f"/{relative}" else None
                )
                artifact = {
                    ".md": "documentation",
                    ".yaml": "openapi",
                    ".yml": "configuration",
                    ".json": "payload_or_config",
                    ".sql": "database",
                    ".py": "client_usage",
                    ".ts": "client_usage",
                }.get(path.suffix.lower(), "text")
                for start in range(0, max(len(text), 1), chunk_size - overlap):
                    precise = text[start : start + chunk_size].strip()
                    if precise:
                        parent = text[max(0, start - 250) : start + chunk_size + 250].strip()
                        self.chunks.append(
                            Chunk(relative, precise, service, artifact, version, parent)
                        )
        self.df = Counter()
        for chunk in self.chunks:
            self.df.update(set(self._tokens(chunk.text)))

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [t.lower() for t in TOKEN.findall(text)]

    @property
    def diagnostics(self) -> dict:
        return {
            "total_indexed_documents": self.document_count,
            "total_chunks": len(self.chunks),
            "average_chunk_size": round(
                sum(len(x.text) for x in self.chunks) / max(len(self.chunks), 1), 1
            ),
            "embedding_model": self.embedding_model,
            "similarity_strategy": self.similarity_strategy,
            "query_generation_strategy": "service + downstream service + endpoint + field + change type",
        }

    def search_documentation(
        self, query: str, k: int = 5, service: str | None = None
    ) -> list[Evidence]:
        q = Counter(self._tokens(query))
        n = max(len(self.chunks), 1)
        ranked = []
        for chunk in self.chunks:
            d = Counter(self._tokens(chunk.text))
            lexical = sum(q[t] * d[t] * (math.log((n + 1) / (self.df[t] + 1)) + 1) for t in q)
            exact = sum(2.5 for token in q if token in chunk.text.lower())
            metadata = 8.0 if service and chunk.service == service else 0.0
            if service and chunk.service not in {service, None}:
                metadata -= 1.5
            score = lexical + exact + metadata
            if score > 0:
                ranked.append((score, chunk))
        selected = []
        seen = set()
        for score, chunk in sorted(ranked, key=lambda x: x[0], reverse=True):
            if chunk.source in seen:
                continue
            seen.add(chunk.source)
            selected.append((score, chunk))
            if len(selected) >= k:
                break
        ceiling = selected[0][0] if selected else 1
        return [
            Evidence(source=c.source, snippet=c.parent[:700], score=round(v / ceiling, 3))
            for v, c in selected
        ]


LocalRetriever = HybridRetriever
