"""The cost counters and the algorithm comparison.

A metric nobody checks is a number that drifts into being wrong while still
looking plausible, which is worse than no number. What is pinned here is what
the panel claims: that the counters are exact and reproducible, that they do
not depend on how the run is being watched, that they count real work rather
than approximating it, and that the ordering the panel shows is the ordering
the clock agrees with.
"""

from __future__ import annotations

import pandas as pd
import pytest

from algorithms import LCM, CloseByOne, InClose, NextClosure
from helpers import load_context
from models import FormalContext
from tracing import metrics, registry

ALGORITHMS = [NextClosure, CloseByOne, InClose, LCM]
IDS = [a.__name__ for a in ALGORITHMS]
DATASETS = ["fca_airlines", "fca_solar_system", "fca_benchmark_20x12"]


def drain(algorithm):
    return sum(1 for _ in algorithm.events(detail=False))


# ------------------------------------------------------------- the counters


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=IDS)
@pytest.mark.parametrize("dataset", DATASETS)
def test_counting_is_reproducible(algorithm, dataset):
    context = load_context(dataset)
    first, second = algorithm(context), algorithm(context)
    drain(first)
    drain(second)
    assert first.cost == second.cost


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=IDS)
@pytest.mark.parametrize("dataset", DATASETS)
def test_cost_does_not_depend_on_granularity(algorithm, dataset):
    """Detailed mode builds an event per candidate and formats labels for it.
    None of that is the algorithm's work, so none of it may be charged."""
    context = load_context(dataset)
    plain, detailed = algorithm(context), algorithm(context)
    drain(plain)
    for _ in detailed.events(detail=True):
        pass
    assert plain.cost == detailed.cost


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=IDS)
def test_counters_start_at_zero_and_move(algorithm):
    instance = algorithm(load_context("fca_airlines"))
    assert instance.cost.work == 0
    drain(instance)
    assert instance.cost.cells > 0
    assert instance.cost.list_ops > 0
    assert instance.cost.work == instance.cost.cells + instance.cost.list_ops
    assert instance.cost.candidates > 0


def test_cells_are_counted_exactly():
    """One derivation reads one row or one column, no more and no less."""
    context = load_context("fca_airlines")
    rows, columns = context.shape

    instance = NextClosure(context)
    instance.derive_objects(0)
    assert instance.cost.cells == rows

    instance = NextClosure(context)
    instance.derive_attributes(0)
    assert instance.cost.cells == columns


@pytest.mark.parametrize("dataset", DATASETS)
def test_in_close_computes_exactly_one_full_closure(dataset):
    """The surprising row in the panel, and the reason it is not a bug:
    In-Close closes once at the root and then only intersects extents."""
    instance = InClose(load_context(dataset))
    drain(instance)
    assert instance.cost.closures == 1
    assert instance.cost.absorbed > 0


@pytest.mark.parametrize("dataset", DATASETS)
def test_only_in_close_absorbs(dataset):
    for algorithm in (NextClosure, CloseByOne, LCM):
        instance = algorithm(load_context(dataset))
        drain(instance)
        assert instance.cost.absorbed == 0, algorithm.__name__


@pytest.mark.parametrize("dataset", DATASETS)
def test_next_closure_never_recurses(dataset):
    """Its space signature: it holds one closed set and nothing else."""
    instance = NextClosure(load_context(dataset))
    drain(instance)
    assert instance.cost.max_depth == 0


# ------------------------------------------- the claim LCM is here to make


@pytest.mark.parametrize("dataset", DATASETS)
def test_lcm_searches_exactly_like_close_by_one(dataset):
    """Same tree, same order, same decisions. The registry description says
    so, and the whole point of the comparison rests on it."""
    context = load_context(dataset)
    lcm, cbo = LCM(context), CloseByOne(context)
    assert [
        (c.objects, c.attributes) for c in lcm.run()
    ] == [(c.objects, c.attributes) for c in cbo.run()]

    drain(lcm)
    drain(cbo)
    assert lcm.cost.candidates == cbo.cost.candidates
    assert lcm.cost.rejected == cbo.cost.rejected
    assert lcm.cost.closures == cbo.cost.closures


@pytest.mark.parametrize("dataset", DATASETS)
def test_lcm_pays_less_for_that_identical_search(dataset):
    context = load_context(dataset)
    lcm, cbo = LCM(context), CloseByOne(context)
    drain(lcm)
    drain(cbo)
    assert lcm.cost.work < cbo.cost.work
    assert lcm.cost.cells < cbo.cost.cells


# ------------------------------------------------------------ the comparison


@pytest.mark.parametrize("dataset", DATASETS)
def test_compare_returns_one_row_per_algorithm_cheapest_first(dataset):
    rows = metrics.compare(load_context(dataset))

    assert [row.algorithm for row in rows] == sorted(
        (row.algorithm for row in rows), key=lambda a: next(
            r.work for r in rows if r.algorithm == a
        )
    )
    assert {row.algorithm for row in rows} == set(registry.ALGORITHMS)
    assert [row.work for row in rows] == sorted(row.work for row in rows)


@pytest.mark.parametrize("dataset", DATASETS)
def test_every_algorithm_finds_the_same_concepts(dataset):
    """If this ever differs, the comparison is between different problems."""
    counts = {row.concepts for row in metrics.compare(load_context(dataset))}
    assert len(counts) == 1


@pytest.mark.parametrize("dataset", ["fca_solar_system", "fca_benchmark_20x12"])
def test_lcm_is_the_cheapest_row(dataset):
    """Not asserted on airlines: at 5 objects by 9 attributes In-Close comes
    out ahead, because LCM's sweep reads the whole row where In-Close's
    intersection stops early, and over 5 objects that constant decides it.
    The ranking the panel shows is real, not a law -- it is measured per
    context, and on a context this small it genuinely goes the other way."""
    rows = metrics.compare(load_context(dataset))
    assert rows[0].algorithm == "lcm"


def test_measurements_are_present_and_sane():
    for row in metrics.compare(load_context("fca_solar_system")):
        assert row.milliseconds > 0
        assert row.peak_bytes > 0
        assert 1 <= row.runs <= metrics.MAX_REPEATS


def test_work_agrees_with_the_clock_on_the_biggest_benchmark():
    """The panel sorts by `work` and shows a time beside it. If the two
    disagreed, one of the columns would be lying. Timing is noisy on small
    contexts, so this asks the question where the gaps are wide."""
    rows = metrics.compare(load_context("fca_benchmark_40x20"))
    by_work = [row.algorithm for row in rows]
    by_time = [row.algorithm for row in sorted(rows, key=lambda r: r.milliseconds)]
    assert by_work == by_time


def test_a_context_too_big_to_benchmark_is_refused_not_attempted():
    with pytest.raises(metrics.TooLarge) as refusal:
        metrics.compare(load_context("fca_benchmark_100x50"))
    assert str(metrics.BENCHMARK_MAX_CONCEPTS) in str(refusal.value)


def test_the_smallest_context_still_measures():
    """One object, one attribute, nothing set. Two concepts, not one: the top
    is ({g}, {}) and the bottom is ({}, {m}), and they are different."""
    context = FormalContext.from_pandas(pd.DataFrame([[0]], index=["g"], columns=["m"]))
    rows = metrics.compare(context)
    assert len(rows) == len(registry.ALGORITHMS)
    assert {row.concepts for row in rows} == {2}
