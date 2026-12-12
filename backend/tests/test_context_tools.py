"""Validation, sub-contexts, iceberg filtering and concept estimates (PLAN.md B7)."""

from __future__ import annotations

import io

import pandas as pd
import pytest

from algorithms import LCM, CloseByOne, InClose, NextClosure
from helpers import DATA_DIR, load_context
from models import FormalContext
from tracing.context_tools import (
    HARD_MAX_CONCEPTS,
    MAX_ATTRIBUTES,
    MAX_OBJECTS,
    MAX_UPLOAD_BYTES,
    ContextError,
    above_support,
    count_concepts,
    parse_csv,
    restrict,
    validate_frame,
)
from tracing.events import ConceptEvent

AIRLINES_CSV = (DATA_DIR / "fca_airlines.csv").read_text()


def frame(matrix, objects=None, attributes=None):
    return pd.DataFrame(
        matrix,
        index=objects or [f"g{i}" for i in range(len(matrix))],
        columns=attributes or [f"m{j}" for j in range(len(matrix[0]))],
    )


# ----------------------------------------------------------------- validation


def test_accepts_every_shipped_dataset():
    for path in sorted(DATA_DIR.glob("*.csv")):
        clean = validate_frame(pd.read_csv(path, index_col=0))
        assert set(pd.unique(clean.to_numpy().ravel()).tolist()) <= {0, 1}
        assert all(isinstance(label, str) for label in clean.index)


def test_accepts_boolean_cells():
    clean = validate_frame(frame([[True, False], [False, True]]))
    assert clean.to_numpy().tolist() == [[1, 0], [0, 1]]


@pytest.mark.parametrize(
    "bad, message",
    [
        (frame([[1]]).iloc[0:0], "empty"),
        (frame([[1, 0]], attributes=["a", "a"]), "Duplicate attribute"),
        (frame([[1, 0], [0, 1]], objects=["g", "g"]), "Duplicate object"),
        (frame([[1, 0], [0, 1]], objects=["g1", " "]), "non-empty name"),
        (frame([[1, 2]]), "must be 0 or 1"),
        (frame([[1, -1]]), "must be 0 or 1"),
        (frame([[1, "yes"]]), "Non-numeric"),
        (frame([[1, None]]), "empty cells"),
    ],
)
def test_rejects_bad_tables(bad, message):
    with pytest.raises(ContextError, match=message):
        validate_frame(bad)


def test_rejects_oversized_tables():
    too_many_objects = frame([[1] for _ in range(MAX_OBJECTS + 1)])
    with pytest.raises(ContextError, match="Too many objects"):
        validate_frame(too_many_objects)

    too_many_attributes = frame([[1] * (MAX_ATTRIBUTES + 1)])
    with pytest.raises(ContextError, match="Too many attributes"):
        validate_frame(too_many_attributes)


def test_parse_csv_round_trips_a_shipped_dataset():
    parsed = parse_csv(AIRLINES_CSV)
    assert parsed.shape == (5, 9)
    assert "Air_Canada" in parsed.index
    assert "Carribean" in parsed.columns


@pytest.mark.parametrize(
    "text, message",
    [
        ("", "empty"),
        ("   \n", "empty"),
        ("name,a,b\ng1,1,1\ng2,1\n", "empty cells"),
        ("name,a,b\ng1,1,x\n", "Non-numeric"),
        ("x" * (MAX_UPLOAD_BYTES + 1), "larger than"),
    ],
)
def test_parse_csv_rejects_bad_input(text, message):
    with pytest.raises(ContextError, match=message):
        parse_csv(text)


def test_parse_csv_reports_a_ragged_row_helpfully():
    with pytest.raises(ContextError) as error:
        parse_csv("name,a,b\ng1,1,1\ng2,1\n")
    assert "commas" in str(error.value)


# ---------------------------------------------------------------- sub-context


def test_restrict_keeps_original_order_and_values():
    full = validate_frame(pd.read_csv(io.StringIO(AIRLINES_CSV), index_col=0))
    sub = restrict(full, attributes=["USA", "Europe"])

    assert list(sub.columns) == ["Europe", "USA"], "original column order is kept"
    assert list(sub.index) == list(full.index)
    for obj in full.index:
        for attr in ("Europe", "USA"):
            assert sub.loc[obj, attr] == full.loc[obj, attr]


def test_restrict_does_not_mutate_the_caller_frame():
    full = frame([[1, 0], [0, 1]])
    before = full.copy()
    restrict(full, objects=["g0"])
    pd.testing.assert_frame_equal(full, before)


def test_restrict_shrinks_the_lattice():
    full = validate_frame(pd.read_csv(io.StringIO(AIRLINES_CSV), index_col=0))
    sub = restrict(full, attributes=["Europe", "USA", "Asia_Pacific"])

    assert count_concepts(FormalContext.from_pandas(full)).concept_count == 6
    assert count_concepts(FormalContext.from_pandas(sub)).concept_count < 6


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"objects": ["nope"]}, "Unknown object"),
        ({"attributes": ["nope"]}, "Unknown attribute"),
    ],
)
def test_restrict_rejects_unknown_labels(kwargs, message):
    with pytest.raises(ContextError, match=message):
        restrict(frame([[1, 0], [0, 1]]), **kwargs)


def test_restrict_rejects_an_empty_selection():
    with pytest.raises(ContextError, match="no objects or no attributes"):
        restrict(frame([[1, 0], [0, 1]]), objects=[])


# ------------------------------------------------------------------- iceberg


@pytest.mark.parametrize("algorithm", [NextClosure, CloseByOne, InClose, LCM])
@pytest.mark.parametrize("dataset", ["fca_airlines", "fca_benchmark_20x12"])
@pytest.mark.parametrize("min_support", [0, 1, 2, 5])
def test_iceberg_keeps_exactly_the_large_extents(algorithm, dataset, min_support):
    context = load_context(dataset)
    events = [
        e for e in algorithm(context).events(detail=False) if isinstance(e, ConceptEvent)
    ]
    kept = list(above_support(events, min_support))

    assert kept == [e for e in events if len(e.extent) >= min_support]


@pytest.mark.parametrize("dataset", ["fca_airlines", "fca_benchmark_20x12"])
@pytest.mark.parametrize("min_support", [1, 2, 3])
def test_iceberg_is_an_order_filter(dataset, min_support):
    """Every superconcept of a kept concept is also kept, so the filtered set is
    the top slice of the lattice and still has the top concept."""
    context = load_context(dataset)
    events = [
        e for e in InClose(context).events(detail=False) if isinstance(e, ConceptEvent)
    ]
    kept = list(above_support(events, min_support))
    kept_extents = {frozenset(e.extent) for e in kept}

    assert kept, "the top concept always survives a support of 1..n"
    assert frozenset(context.objects) in kept_extents

    for event in events:
        extent = frozenset(event.extent)
        for kept_extent in kept_extents:
            if kept_extent < extent:  # a strict superconcept of something kept
                assert extent in kept_extents


def test_iceberg_of_zero_is_a_passthrough():
    context = load_context("fca_airlines")
    events = [
        e for e in InClose(context).events(detail=False) if isinstance(e, ConceptEvent)
    ]
    assert list(above_support(events, 0)) == events
    assert list(above_support(events, -3)) == events


# ------------------------------------------------------------------ estimates


@pytest.mark.parametrize(
    "dataset, expected",
    [("fca_airlines", 6), ("fca_benchmark_20x12", 88), ("fca_benchmark_40x20", 546)],
)
def test_count_concepts_is_exact_below_the_cap(dataset, expected):
    estimate = count_concepts(load_context(dataset))
    assert estimate.concept_count == expected
    assert estimate.exact
    assert not estimate.hit_cap


def test_count_concepts_reports_hitting_the_cap():
    estimate = count_concepts(load_context("fca_benchmark_40x20"), cap=50)
    assert estimate.concept_count == 50
    assert estimate.hit_cap
    assert not estimate.exact


def test_count_concepts_honours_min_support():
    context = load_context("fca_benchmark_20x12")
    full = count_concepts(context).concept_count
    iceberg = count_concepts(context, min_support=5).concept_count
    assert 0 < iceberg < full


def test_count_concepts_is_bounded_on_the_big_benchmark():
    """100x50 has 32,669 concepts; the estimate must stop early, not enumerate."""
    estimate = count_concepts(load_context("fca_benchmark_100x50"), cap=HARD_MAX_CONCEPTS)
    assert estimate.concept_count == HARD_MAX_CONCEPTS
    assert estimate.hit_cap
