from __future__ import annotations

import re
from pathlib import Path

from app.models import Change

TABLE = re.compile(r"CREATE\s+TABLE\s+(\w+)\s*\((.*?)\);", re.IGNORECASE | re.DOTALL)


def _parse(path: Path) -> dict[str, dict[str, dict]]:
    text = re.sub(r"--.*", "", path.read_text())
    tables = {}
    for name, body in TABLE.findall(text):
        cols = {}
        for raw in body.split(","):
            line = raw.strip()
            if not line or re.match(
                r"(PRIMARY|FOREIGN|CONSTRAINT|UNIQUE|CHECK)\b", line, re.IGNORECASE
            ):
                continue
            bits = line.split()
            if len(bits) >= 2:
                cols[bits[0].strip('"')] = {
                    "type": bits[1].upper(),
                    "nullable": "NOT NULL" not in line.upper(),
                }
        tables[name] = cols
    if "CREATE TABLE" in text.upper() and not tables:
        raise ValueError(f"Malformed SQL schema {path}: unable to parse CREATE TABLE")
    return tables


def compare_database_schema(old_path: Path, new_path: Path, service: str) -> list[Change]:
    old, new = _parse(old_path), _parse(new_path)
    out = []
    for table in sorted(old.keys() - new.keys()):
        out.append(
            Change(
                source_service=service,
                artifact="database",
                path=table,
                change="TABLE_REMOVED",
                before=table,
                breaking=True,
                deterministic_severity="CRITICAL",
            )
        )
    for table in sorted(new.keys() - old.keys()):
        out.append(
            Change(
                source_service=service,
                artifact="database",
                path=table,
                change="TABLE_ADDED",
                after=table,
                deterministic_severity="LOW",
            )
        )
    for table in sorted(old.keys() & new.keys()):
        a, b = old[table], new[table]
        removed, added = a.keys() - b.keys(), b.keys() - a.keys()
        for col in sorted(removed):
            out.append(
                Change(
                    source_service=service,
                    artifact="database",
                    path=table,
                    field=col,
                    change="COLUMN_REMOVED",
                    before=a[col],
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
        for col in sorted(added):
            required = not b[col]["nullable"]
            out.append(
                Change(
                    source_service=service,
                    artifact="database",
                    path=table,
                    field=col,
                    change="COLUMN_ADDED",
                    after=b[col],
                    breaking=required,
                    deterministic_severity="HIGH" if required else "LOW",
                )
            )
        for col in sorted(a.keys() & b.keys()):
            if a[col]["type"] != b[col]["type"]:
                out.append(
                    Change(
                        source_service=service,
                        artifact="database",
                        path=table,
                        field=col,
                        change="COLUMN_TYPE_CHANGED",
                        before=a[col]["type"],
                        after=b[col]["type"],
                        breaking=True,
                        deterministic_severity="HIGH",
                    )
                )
            if a[col]["nullable"] and not b[col]["nullable"]:
                out.append(
                    Change(
                        source_service=service,
                        artifact="database",
                        path=table,
                        field=col,
                        change="NULLABLE_TO_NOT_NULL",
                        before=True,
                        after=False,
                        breaking=True,
                        deterministic_severity="HIGH",
                    )
                )
    return out
