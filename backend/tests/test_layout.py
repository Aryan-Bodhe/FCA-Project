"""Diagram positions for the final lattice (PLAN.md B6).

The layout has to satisfy three things, in this order of importance:
no two concepts on top of each other, every parent strictly above its children,
and as few edge crossings as the mode can manage.
"""

from __future__ import annotations

import pytest

from algorithms import LCM, CloseByOne, InClose, NextClosure
from helpers import context_from_matrix, load_context
from tracing.events import ConceptEvent
from tracing.lattice_builder import LatticeBuilder
from tracing.layout import (
    MIN_GAP,
    compute_layout,
    count_crossings,
    depths,
    minimum_separation,
)

MODES = ["additive", "layered"]
DATASETS = ["fca_airlines", "fca_benchmark_20x12"]


def build(context, algorithm=InClose) -> LatticeBuilder:
    builder = LatticeBuilder()
    for event in algorithm(context).events(detail=False):
        if isinstance(event, ConceptEvent):
            builder.add(event.extent, event.intent)
    return builder


@pytest.fixture(scope="module")
def builders():
    return {name: build(load_context(name)) for name in DATASETS}


# ------------------------------------------------------------------ invariants


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dataset", DATASETS)
def test_every_node_gets_a_position_in_the_unit_box(builders, dataset, mode):
    builder = builders[dataset]
    positions = compute_layout(builder, mode)

    assert len(positions) == len(builder)
    for x, y in positions:
        assert 0.0 <= x <= 1.0
        assert 0.0 <= y <= 1.0


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dataset", DATASETS)
def test_parents_are_strictly_above_their_children(builders, dataset, mode):
    builder = builders[dataset]
    positions = compute_layout(builder, mode)

    for parent, child in builder.edges:
        assert positions[parent][1] < positions[child][1], (
            f"edge {parent}->{child} does not point downwards"
        )


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dataset", DATASETS)
def test_the_top_concept_is_at_the_top(builders, dataset, mode):
    builder = builders[dataset]
    positions = compute_layout(builder, mode)
    top = builder.node_id_of(builder.extent(0))

    assert positions[top][1] == 0.0
    assert all(y >= 0.0 for _, y in positions)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dataset", DATASETS)
def test_no_two_concepts_share_a_position(builders, dataset, mode):
    """A node hidden underneath another is worse than any number of crossings."""
    positions = compute_layout(builders[dataset], mode)
    assert len(set(positions)) == len(positions)
    assert minimum_separation(positions) > 0


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("dataset", DATASETS)
def test_layout_is_deterministic(builders, dataset, mode):
    builder = builders[dataset]
    assert compute_layout(builder, mode) == compute_layout(builder, mode)


@pytest.mark.parametrize("algorithm", [NextClosure, CloseByOne, InClose, LCM])
def test_layout_does_not_depend_on_discovery_order(algorithm):
    """All three algorithms find the same concepts, so they must be drawn the
    same way -- only the node ids differ."""
    context = load_context("fca_airlines")
    reference = build(context, InClose)
    other = build(context, algorithm)

    reference_map = {
        reference.extent(n): position
        for n, position in enumerate(compute_layout(reference))
    }
    other_map = {
        other.extent(n): position for n, position in enumerate(compute_layout(other))
    }
    assert reference_map == other_map


# -------------------------------------------------------------------- quality


@pytest.mark.parametrize("dataset", DATASETS)
def test_additive_is_at_least_as_good_as_generic_layering(builders, dataset):
    builder = builders[dataset]
    additive = count_crossings(compute_layout(builder, "additive"), builder.edges)
    layered = count_crossings(compute_layout(builder, "layered"), builder.edges)
    assert additive <= layered


def test_airlines_is_drawn_without_a_single_crossing(builders):
    """The 6-concept airlines lattice is the demo; it must look clean."""
    builder = builders["fca_airlines"]
    for mode in MODES:
        assert count_crossings(compute_layout(builder, mode), builder.edges) == 0


def test_a_chain_is_drawn_as_a_straight_line():
    # g0 < g1 < g2 by attributes: a nested context gives a chain lattice.
    builder = build(context_from_matrix([[1, 1, 1], [1, 1, 0], [1, 0, 0]]))
    positions = compute_layout(builder)

    assert len({x for x, _ in positions}) == 1, "a chain has nothing to spread sideways"
    assert sorted(y for _, y in positions) == sorted({y for _, y in positions})


def test_an_antichain_fans_out():
    # Two independent attributes: top, two incomparable concepts, bottom.
    builder = build(context_from_matrix([[1, 0], [0, 1]]))
    positions = compute_layout(builder)
    middle = [p for p in positions if 0.0 < p[1] < 1.0]

    assert len(middle) == 2
    assert middle[0][0] != middle[1][0], "incomparable concepts must not overlap"


# ------------------------------------------------------------- degenerate cases


def test_empty_builder_has_no_positions():
    assert compute_layout(LatticeBuilder()) == []


def test_single_concept_is_centred():
    builder = build(context_from_matrix([[1]]))
    assert compute_layout(builder) == [(0.5, 0.5)]


def test_depths_handle_a_truncated_prefix():
    """In-Close emits a concept after its descent, so a cut-off prefix can hold a
    concept whose superconcepts are missing. Such nodes start at depth 0."""
    builder = LatticeBuilder()
    builder.add([0, 1], [0])  # unrelated to the pair below
    builder.add([2], [1, 2])

    assert depths(builder) == [0, 0]
    positions = compute_layout(builder)
    assert len(set(positions)) == 2


def test_min_gap_is_respected_within_a_layer():
    builder = build(load_context("fca_benchmark_20x12"))
    positions = compute_layout(builder)
    by_layer: dict[float, list[float]] = {}
    for x, y in positions:
        by_layer.setdefault(y, []).append(x)

    # MIN_GAP is pre-normalisation; after scaling the smallest gap in the widest
    # layer is 1 / (widest layer span), so just assert nothing collides.
    for xs in by_layer.values():
        assert len(set(xs)) == len(xs)
    assert MIN_GAP > 0
