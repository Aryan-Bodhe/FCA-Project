"""Measure every algorithm on one context, so they can be compared.

Two kinds of number come back, and they are not equally trustworthy.

The counters from `algorithms/cost.py` are **exact and reproducible**: run this
on another machine and they do not move. They are what a report should quote.

Time and peak memory are **measurements**, and they wobble. Time is taken as
the best of several runs rather than the average, because a slow run only ever
means something else interrupted it; the fastest run is the one least polluted.
Memory comes from `tracemalloc`, in its own run, because tracing allocations
roughly halves the speed and would corrupt the timing.

Nothing here is capped mid-run. A partial enumeration is not comparable across
algorithms -- they reach the hundredth concept having explored different parts
of the tree -- so a context too big to benchmark is refused outright rather
than measured badly.
"""

from __future__ import annotations

import time
import tracemalloc
from dataclasses import dataclass

from algorithms.base import BaseAlgorithm
from models import FormalContext
from tracing import registry
from tracing.context_tools import count_concepts

#: Above this many concepts the whole comparison is refused. Each algorithm is
#: run several times, so the wait grows fast; this keeps it near a second.
BENCHMARK_MAX_CONCEPTS = 1000

#: Keep timing a run until this much time has gone by, up to `MAX_REPEATS`.
#: A single pass over a small context is mostly measurement noise.
MIN_TIMED_MS = 50.0
MAX_REPEATS = 7


@dataclass(frozen=True)
class AlgorithmMetrics:
    """One row of the comparison."""

    algorithm: str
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


class TooLarge(Exception):
    """The context has more concepts than `BENCHMARK_MAX_CONCEPTS`."""


def _drain(algorithm: BaseAlgorithm) -> int:
    """Run an enumeration to the end without keeping the concepts."""
    return sum(1 for _ in algorithm.events(detail=False))


def measure(context: FormalContext, info: registry.AlgorithmInfo) -> AlgorithmMetrics:
    """Counters, best-of-n time and peak allocation for one algorithm."""
    counted = info.algorithm(context)
    events = _drain(counted)
    cost = counted.cost

    best_ms = float("inf")
    elapsed = 0.0
    runs = 0
    while runs < MAX_REPEATS and (runs == 0 or elapsed < MIN_TIMED_MS):
        algorithm = info.algorithm(context)
        start = time.perf_counter()
        _drain(algorithm)
        taken = (time.perf_counter() - start) * 1000
        best_ms = min(best_ms, taken)
        elapsed += taken
        runs += 1

    tracemalloc.start()
    _drain(info.algorithm(context))
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    return AlgorithmMetrics(
        algorithm=info.id,
        name=info.name,
        # `events()` yields one ConceptEvent per concept at this granularity.
        concepts=events,
        work=cost.work,
        cells=cost.cells,
        list_ops=cost.list_ops,
        closures=cost.closures,
        candidates=cost.candidates,
        rejected=cost.rejected,
        absorbed=cost.absorbed,
        max_depth=cost.max_depth,
        milliseconds=round(best_ms, 3),
        peak_bytes=peak,
        runs=runs,
    )


def compare(context: FormalContext) -> list[AlgorithmMetrics]:
    """Every registered algorithm on this context, cheapest first.

    Raises `TooLarge` rather than keeping the caller waiting. The estimate it
    checks first stops counting at the cap, so the refusal is quick.
    """
    estimate = count_concepts(context, cap=BENCHMARK_MAX_CONCEPTS)
    if estimate.hit_cap:
        raise TooLarge(
            f"This context has more than {BENCHMARK_MAX_CONCEPTS} concepts. "
            f"Benchmarking runs every algorithm several times over, so it is "
            f"only offered below that. Select fewer objects or attributes."
        )

    rows = [measure(context, info) for info in registry.ALGORITHMS.values()]
    return sorted(rows, key=lambda row: row.work)
