"""Request and response bodies for the API (PLAN.md C1 / §4).

The trace itself is `tracing.schema.Trace`; this module only covers what wraps
it. Everything inherits the camelCase aliasing used by the trace contract, so the
whole API speaks one convention.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from tracing.schema import AlgorithmId, CamelModel, Granularity, LayoutMode

ContextKind = Literal["dataset", "upload"]


class ContextRef(CamelModel):
    """Which context to work on: a file in `data/` or an uploaded one."""

    kind: ContextKind = "dataset"
    id: str


class DatasetSummary(CamelModel):
    id: str
    name: str
    file_name: str
    object_count: int
    attribute_count: int
    density: float


class ContextDetail(CamelModel):
    """A context with its full incidence table, for the cross-table panel."""

    id: str
    kind: ContextKind
    name: str
    objects: list[str]
    attributes: list[str]
    matrix: list[list[int]]


class AlgorithmSummary(CamelModel):
    id: AlgorithmId
    name: str
    description: str
    supports_detailed: bool


class Selection(CamelModel):
    """A sub-context plus a minimum-support filter.

    `objects` / `attributes` of `None` mean "keep all"; `minSupport` of 0 means
    "no iceberg filter".
    """

    context: ContextRef
    objects: list[str] | None = None
    attributes: list[str] | None = None
    min_support: int = Field(default=0, ge=0)


class EstimateRequest(Selection):
    pass


class EstimateResponse(CamelModel):
    """How big this lattice would be, before paying to draw it."""

    concept_count: int
    hit_cap: bool  # True => there are MORE than conceptCount concepts
    exact: bool
    cap: int
    object_count: int
    attribute_count: int
    within_default_limit: bool


class TraceRequest(Selection):
    algorithm: AlgorithmId = "next_closure"
    granularity: Granularity = "concept"
    layout_mode: LayoutMode = "additive"
    max_concepts: int | None = Field(default=None, ge=1)
    max_steps: int | None = Field(default=None, ge=2)


class MetricsRequest(Selection):
    """Which context to benchmark.

    `minSupport` is accepted (it comes from the same `Selection`) and ignored:
    it filters concepts *after* enumeration, so it cannot change how hard the
    algorithms worked to find them.
    """


class AlgorithmCost(CamelModel):
    """One algorithm's bill for enumerating a context."""

    algorithm: AlgorithmId
    name: str
    concepts: int
    work: int
    cells: int
    list_ops: int
    closures: int
    candidates: int
    rejected: int
    absorbed: int
    max_depth: int
    milliseconds: float
    peak_bytes: int
    runs: int


class MetricsResponse(CamelModel):
    """The comparison, cheapest first, or a reason there isn't one."""

    rows: list[AlgorithmCost]
    object_count: int
    attribute_count: int
    too_large: bool = False
    detail: str | None = None
    benchmark_cap: int


class Limits(CamelModel):
    """Everything the UI needs to show sensible bounds without guessing."""

    max_objects: int
    max_attributes: int
    max_upload_bytes: int
    default_max_concepts: int
    hard_max_concepts: int
    default_max_steps: int
    hard_max_steps: int


class ErrorBody(CamelModel):
    detail: str
