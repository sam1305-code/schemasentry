from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.models import Change

METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _load(path: Path) -> dict:
    try:
        value = yaml.safe_load(path.read_text()) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"Malformed OpenAPI document {path}: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("paths", {}), dict):
        raise TypeError(f"Malformed OpenAPI document {path}: paths must be an object")
    return value


def _resolve(spec: dict, value: Any) -> Any:
    if isinstance(value, dict) and "$ref" in value:
        node: Any = spec
        for part in value["$ref"].removeprefix("#/").split("/"):
            node = node[part]
        return node
    return value


def _schema(spec: dict, op: dict, response: bool = False) -> dict:
    if response:
        responses = op.get("responses", {})
        item = responses.get("200") or responses.get("201") or next(iter(responses.values()), {})
    else:
        item = op.get("requestBody", {})
    content = item.get("content", {}) if isinstance(item, dict) else {}
    media = content.get("application/json") or next(iter(content.values()), {})
    return _resolve(spec, media.get("schema", {})) if isinstance(media, dict) else {}


def _compare_schema(service: str, path: str, area: str, old: dict, new: dict) -> list[Change]:
    result: list[Change] = []
    old_props, new_props = old.get("properties", {}), new.get("properties", {})
    old_req, new_req = set(old.get("required", [])), set(new.get("required", []))
    for name in sorted(old_props.keys() - new_props.keys()):
        result.append(
            Change(
                source_service=service,
                artifact="openapi",
                path=path,
                field=name,
                change=f"{area}_PROPERTY_REMOVED",
                before=old_props[name],
                breaking=True,
                deterministic_severity="HIGH",
            )
        )
    for name in sorted(new_props.keys() - old_props.keys()):
        required = name in new_req
        result.append(
            Change(
                source_service=service,
                artifact="openapi",
                path=path,
                field=name,
                change=f"{area}_PROPERTY_ADDED",
                after=new_props[name],
                breaking=required,
                deterministic_severity="HIGH" if required else "LOW",
            )
        )
    for name in sorted(old_props.keys() & new_props.keys()):
        a, b = old_props[name], new_props[name]
        if a.get("type") != b.get("type"):
            result.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=name,
                    change=f"{area}_TYPE_CHANGED",
                    before=a.get("type"),
                    after=b.get("type"),
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
        if a.get("type") == b.get("type") == "array":
            old_item, new_item = a.get("items", {}), b.get("items", {})
            if old_item.get("type") != new_item.get("type"):
                result.append(
                    Change(
                        source_service=service,
                        artifact="openapi",
                        path=path,
                        field=name,
                        change=f"{area}_ARRAY_ITEM_TYPE_CHANGED",
                        before=old_item.get("type"),
                        after=new_item.get("type"),
                        breaking=True,
                        deterministic_severity="HIGH",
                    )
                )
        if a.get("nullable") is True and b.get("nullable") is False:
            result.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=name,
                    change=f"{area}_NULLABLE_TO_NON_NULLABLE",
                    before=True,
                    after=False,
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
        if a.get("type") == b.get("type") == "object":
            nested = _compare_schema(service, path, f"{area}_NESTED", a, b)
            for item in nested:
                item.field = f"{name}.{item.field}" if item.field else name
            result.extend(nested)
        removed = set(a.get("enum", [])) - set(b.get("enum", []))
        added = set(b.get("enum", [])) - set(a.get("enum", []))
        if removed:
            result.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=name,
                    change=f"{area}_ENUM_VALUES_REMOVED",
                    before=sorted(removed),
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
        if added:
            result.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=name,
                    change=f"{area}_ENUM_VALUES_ADDED",
                    after=sorted(added),
                    breaking=False,
                    deterministic_severity="LOW",
                )
            )
        if name not in old_req and name in new_req:
            result.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=name,
                    change=f"{area}_REQUIRED_ADDED",
                    before=False,
                    after=True,
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
    return result


def compare_openapi_versions(old_path: Path, new_path: Path, service: str) -> list[Change]:
    old, new = _load(old_path), _load(new_path)
    changes: list[Change] = []
    old_paths, new_paths = old.get("paths", {}), new.get("paths", {})
    for path in sorted(old_paths.keys() - new_paths.keys()):
        changes.append(
            Change(
                source_service=service,
                artifact="openapi",
                path=path,
                change="ENDPOINT_REMOVED",
                before=list(old_paths[path]),
                breaking=True,
                deterministic_severity="CRITICAL",
            )
        )
    for path in sorted(new_paths.keys() - old_paths.keys()):
        changes.append(
            Change(
                source_service=service,
                artifact="openapi",
                path=path,
                change="ENDPOINT_ADDED",
                after=list(new_paths[path]),
                deterministic_severity="LOW",
            )
        )
    for path in sorted(old_paths.keys() & new_paths.keys()):
        om = METHODS & old_paths[path].keys()
        nm = METHODS & new_paths[path].keys()
        for method in sorted(om - nm):
            changes.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=method,
                    change="HTTP_METHOD_REMOVED",
                    before=method,
                    breaking=True,
                    deterministic_severity="HIGH",
                )
            )
        for method in sorted(nm - om):
            changes.append(
                Change(
                    source_service=service,
                    artifact="openapi",
                    path=path,
                    field=method,
                    change="HTTP_METHOD_ADDED",
                    after=method,
                    deterministic_severity="LOW",
                )
            )
        for method in sorted(om & nm):
            old_op, new_op = old_paths[path][method], new_paths[path][method]
            old_codes, new_codes = (
                set(old_op.get("responses", {})),
                set(new_op.get("responses", {})),
            )
            for code in sorted(old_codes - new_codes):
                changes.append(
                    Change(
                        source_service=service,
                        artifact="openapi",
                        path=path,
                        field=code,
                        change="RESPONSE_CODE_REMOVED",
                        before=code,
                        breaking=True,
                        deterministic_severity="HIGH",
                    )
                )

            def params(op):
                return {
                    (p.get("in"), p.get("name")): p
                    for p in op.get("parameters", [])
                    if isinstance(p, dict)
                }

            old_params, new_params = params(old_op), params(new_op)
            for where, name in sorted(old_params.keys() - new_params.keys()):
                changes.append(
                    Change(
                        source_service=service,
                        artifact="openapi",
                        path=path,
                        field=name,
                        change=f"{where.upper()}_PARAMETER_REMOVED",
                        before=old_params[(where, name)],
                        breaking=True,
                        deterministic_severity="HIGH",
                    )
                )
            for where, name in sorted(new_params.keys() - old_params.keys()):
                required = bool(new_params[(where, name)].get("required"))
                changes.append(
                    Change(
                        source_service=service,
                        artifact="openapi",
                        path=path,
                        field=name,
                        change=f"{where.upper()}_PARAMETER_ADDED",
                        after=new_params[(where, name)],
                        breaking=required,
                        deterministic_severity="HIGH" if required else "LOW",
                    )
                )
            for area, response in (("REQUEST", False), ("RESPONSE", True)):
                changes += _compare_schema(
                    service,
                    path,
                    area,
                    _schema(old, old_paths[path][method], response),
                    _schema(new, new_paths[path][method], response),
                )
    return changes
