"""Concept-count estimates and the trace itself (PLAN.md §4)."""

from __future__ import annotations

from functools import lru_cache

from fastapi import APIRouter

from api.schemas import EstimateRequest, EstimateResponse, TraceRequest
from api.services import contexts
from tracing.context_tools import (
    DEFAULT_MAX_CONCEPTS,
    DEFAULT_MAX_STEPS,
    HARD_MAX_CONCEPTS,
    count_concepts,
)
from tracing.generator import generate_trace
from tracing.schema import Trace

router = APIRouter(tags=["trace"])


@router.post("/estimate", response_model=EstimateResponse)
def estimate(request: EstimateRequest) -> EstimateResponse:
    """How many concepts this selection has, stopping once the cap is passed.

    The UI calls this while the user is still choosing attributes, so it can warn
    that a lattice will be truncated *before* generating it.
    """
    _, context, _ = contexts.resolve(
        request.context.kind, request.context.id, request.objects, request.attributes
    )
    result = _cached_estimate(
        request.context.kind,
        request.context.id,
        _key(request.objects),
        _key(request.attributes),
        request.min_support,
    )
    rows, columns = context.shape
    return EstimateResponse(
        concept_count=result.concept_count,
        hit_cap=result.hit_cap,
        exact=result.exact,
        cap=HARD_MAX_CONCEPTS,
        object_count=rows,
        attribute_count=columns,
        within_default_limit=not result.hit_cap
        and result.concept_count <= DEFAULT_MAX_CONCEPTS,
    )


@router.post("/trace", response_model=Trace, response_model_exclude_none=True)
def trace(request: TraceRequest) -> Trace:
    """The whole step-by-step construction, in one response.

    Returning every step up front keeps Back/Next purely client-side: no server
    session, no round trip per click, and the same trace can be cached and
    shared. Hitting a cap is not an error -- the trace comes back with
    `meta.truncated` set.
    """
    return _cached_trace(
        request.context.kind,
        request.context.id,
        _key(request.objects),
        _key(request.attributes),
        request.algorithm,
        request.granularity,
        request.layout_mode,
        request.min_support,
        request.max_concepts or DEFAULT_MAX_CONCEPTS,
        request.max_steps or DEFAULT_MAX_STEPS,
    )


def _key(labels: list[str] | None) -> tuple[str, ...] | None:
    """Hashable, order-insensitive form of a selection, for the caches."""
    return None if labels is None else tuple(sorted(labels))


@lru_cache(maxsize=64)
def _cached_estimate(kind, context_id, objects, attributes, min_support):
    _, context, _ = contexts.resolve(
        kind,
        context_id,
        None if objects is None else list(objects),
        None if attributes is None else list(attributes),
    )
    return count_concepts(context, min_support=min_support)


@lru_cache(maxsize=32)
def _cached_trace(
    kind,
    context_id,
    objects,
    attributes,
    algorithm,
    granularity,
    layout_mode,
    min_support,
    max_concepts,
    max_steps,
) -> Trace:
    source, context, restricted = contexts.resolve(
        kind,
        context_id,
        None if objects is None else list(objects),
        None if attributes is None else list(attributes),
    )
    return generate_trace(
        context,
        dataset=source.id,
        algorithm=algorithm,
        granularity=granularity,
        layout_mode=layout_mode,
        min_support=min_support,
        max_concepts=max_concepts,
        max_steps=max_steps,
        restricted=restricted,
    )


def clear_caches() -> None:
    """Used by tests and after an upload is evicted."""
    _cached_estimate.cache_clear()
    _cached_trace.cache_clear()
