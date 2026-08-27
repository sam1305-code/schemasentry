from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from pydantic import BaseModel, ValidationError


class LLMRecommendation(BaseModel):
    action: str
    compatibility_option: str
    citations: list[str]


def validated_llm_call(
    call: Callable[[], Any], timeout_seconds: float = 5
) -> LLMRecommendation | None:
    """Bounded structured-output adapter; invalid/late provider output safely falls back."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(call)
        try:
            raw = future.result(timeout=timeout_seconds)
        except Exception:  # noqa: BLE001 - provider SDKs expose heterogeneous exception types
            return None
    try:
        return LLMRecommendation.model_validate(raw)
    except ValidationError:
        return None
