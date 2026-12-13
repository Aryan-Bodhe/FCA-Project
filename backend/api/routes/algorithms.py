"""The algorithm picker's options (PLAN.md §4)."""

from __future__ import annotations

from fastapi import APIRouter

from api.schemas import AlgorithmSummary
from tracing.registry import ALGORITHMS

router = APIRouter(tags=["algorithms"])


@router.get("/algorithms", response_model=list[AlgorithmSummary])
def list_algorithms() -> list[AlgorithmSummary]:
    return [
        AlgorithmSummary(
            id=info.id,
            name=info.name,
            description=info.description,
            supports_detailed=info.supports_detailed,
        )
        for info in ALGORITHMS.values()
    ]
