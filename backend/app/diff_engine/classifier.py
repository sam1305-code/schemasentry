from __future__ import annotations

from typing import Any

SAFE_MARKERS = {"ADDED", "DESCRIPTION_CHANGED", "INDEX_ADDED", "DEPRECATED_BUT_PRESENT"}
BREAKING_MARKERS = {
    "REMOVED",
    "TYPE_CHANGED",
    "ITEM_TYPE_CHANGED",
    "OPTIONAL_TO_REQUIRED",
    "NON_NULLABLE",
    "RENAMED",
    "FOREIGN_KEY_CHANGED",
    "OBJECT_TO_SCALAR",
    "ALL_OF_NESTED_REQUIRED",
    "CYCLIC_DEPENDENCY_IMPACT",
    "CASE_ONLY",
    "UNICODE_CONFUSABLE",
}


def classify_normalized(change: dict[str, Any]) -> bool | None:
    """Classify normalized facts without reading evaluation labels or prose instructions."""
    kind = str(change.get("change", "")).upper()
    if change.get("conflicting_evidence") or kind == "MALFORMED_REF_SAFE_FAILURE":
        return None
    if change.get("compatibility") or change.get("unused_by_consumer"):
        return False
    if "ADDED_REQUIRED" in kind or "ADDED_NOT_NULL" in kind:
        return True
    if "ADDED_OPTIONAL" in kind or "ADDED_NULLABLE" in kind:
        return False
    if any(marker in kind for marker in BREAKING_MARKERS):
        return True
    if kind in SAFE_MARKERS or any(kind.endswith(marker) for marker in SAFE_MARKERS):
        return False
    return None
