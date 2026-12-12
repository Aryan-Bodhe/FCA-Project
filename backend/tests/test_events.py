"""The `events()` stream of each algorithm (PLAN.md B3/B4).

`events()` is the single implementation of each algorithm and `run()` is a thin
label-remapping wrapper over it, so the main job here is to pin that the two
cannot drift and that every event carries a genuine, closed concept.
"""

from __future__ import annotations

import inspect
import itertools
import random

import pytest

from algorithms import LCM, CloseByOne, InClose, NextClosure
from helpers import context_from_matrix, index_concepts, load_context
from tracing.events import CandidateEvent, ConceptEvent

ALGORITHMS = [NextClosure, CloseByOne, InClose, LCM]
DATASETS = ["fca_airlines", "fca_benchmark_20x12", "fca_benchmark_40x20"]


@pytest.fixture(scope="module")
def contexts():
    return {name: load_context(name) for name in DATASETS}


def concepts_of(events):
    return [e for e in events if isinstance(e, ConceptEvent)]


def candidates_of(events):
    return [e for e in events if isinstance(e, CandidateEvent)]


# --------------------------------------------------------------- events vs run


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_event_stream_matches_run_exactly(contexts, algorithm, dataset):
    """Same concepts, same order, as integer indices."""
    context = contexts[dataset]

    from_events = [
        (frozenset(e.extent), frozenset(e.intent))
        for e in concepts_of(algorithm(context).events(detail=False))
    ]
    from_run = index_concepts(context, algorithm(context).run())

    assert from_events == from_run


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_detail_does_not_change_the_concepts(contexts, algorithm, dataset):
    context = contexts[dataset]
    plain = concepts_of(algorithm(context).events(detail=False))
    detailed = concepts_of(algorithm(context).events(detail=True))
    assert plain == detailed


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_plain_stream_has_no_candidates(contexts, algorithm, dataset):
    """`detail=False` must not even build candidate objects: that is the fast path."""
    assert candidates_of(algorithm(contexts[dataset]).events(detail=False)) == []


# ------------------------------------------------------------- event integrity


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_every_concept_event_is_a_sorted_closed_pair(contexts, algorithm, dataset):
    context = contexts[dataset]
    algo = algorithm(context)

    for event in concepts_of(algo.events(detail=False)):
        extent, intent = list(event.extent), list(event.intent)
        assert extent == sorted(set(extent)), "extent must be sorted and unique"
        assert intent == sorted(set(intent)), "intent must be sorted and unique"
        # The pair is a formal concept: each side derives the other.
        assert extent == sorted(algo.compute_extent(intent))
        assert intent == sorted(algo.compute_intent(extent))


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_first_event_is_the_top_concept(contexts, algorithm, dataset):
    """The trace generator relies on this: node 0 is the top of the lattice."""
    context = contexts[dataset]
    first = next(iter(algorithm(context).events(detail=False)))
    assert isinstance(first, ConceptEvent)
    assert list(first.extent) == list(context.objects)


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
def test_events_is_lazy(contexts, algorithm):
    """`events()` must stay a generator so the UI can show progress / stop early."""
    stream = algorithm(contexts["fca_benchmark_40x20"]).events(detail=True)
    assert inspect.isgenerator(stream)
    head = list(itertools.islice(stream, 3))
    assert len(head) == 3
    stream.close()


# ------------------------------------------------------- candidate bookkeeping


@pytest.mark.parametrize(
    "algorithm", [NextClosure, CloseByOne, LCM], ids=lambda a: a.__name__
)
@pytest.mark.parametrize("dataset", DATASETS)
def test_accepted_candidate_precedes_each_concept(contexts, algorithm, dataset):
    """NextClosure and Close-by-One emit a concept as soon as a candidate passes."""
    events = list(algorithm(contexts[dataset]).events(detail=True))

    assert isinstance(events[0], ConceptEvent), "the seed concept has no candidate"
    for i, event in enumerate(events[1:], start=1):
        if isinstance(event, ConceptEvent):
            previous = events[i - 1]
            assert isinstance(previous, CandidateEvent)
            assert previous.outcome == "accepted"
            assert previous.closure == event.intent
            assert previous.candidate_extent == event.extent


@pytest.mark.parametrize("dataset", DATASETS)
def test_inclose_emits_its_concept_after_the_descent(contexts, dataset):
    """In-Close completes an intent while recursing, so the concept trails its
    candidate. One accepted candidate still corresponds to one concept."""
    events = list(InClose(contexts[dataset]).events(detail=True))
    concepts = concepts_of(events)
    accepted = [c for c in candidates_of(events) if c.outcome == "accepted"]

    assert len(accepted) == len(concepts) - 1, "seed concept aside, one each"

    concept_extents = {c.extent for c in concepts}
    for candidate in accepted:
        assert candidate.candidate_extent in concept_extents


@pytest.mark.parametrize("dataset", DATASETS)
def test_only_inclose_absorbs(contexts, dataset):
    """`absorbed` is In-Close's 'attribute joins the closure' case."""
    for algorithm in (NextClosure, CloseByOne):
        events = algorithm(contexts[dataset]).events(detail=True)
        assert not [c for c in candidates_of(events) if c.outcome == "absorbed"]


@pytest.mark.parametrize("algorithm", ALGORITHMS, ids=lambda a: a.__name__)
@pytest.mark.parametrize("dataset", DATASETS)
def test_every_candidate_explains_itself(contexts, algorithm, dataset):
    """The reason string is what the UI shows; it must never be empty."""
    for candidate in candidates_of(algorithm(contexts[dataset]).events(detail=True)):
        assert candidate.reason.strip()
        assert candidate.attribute in contexts[dataset].attributes
        assert candidate.accepted == (candidate.outcome == "accepted")


# ------------------------------------------------------------ closure helper


@pytest.mark.parametrize("seed", range(10))
def test_closure_with_extent_agrees_with_the_original_helpers(seed):
    rng = random.Random(seed)
    rows, cols = rng.randint(1, 6), rng.randint(1, 6)
    matrix = [[rng.randint(0, 1) for _ in range(cols)] for _ in range(rows)]
    context = context_from_matrix(matrix)
    algo = NextClosure(context)

    for _ in range(10):
        attrs = sorted(rng.sample(context.attributes, rng.randint(0, cols)))
        extent, closure = algo.closure_with_extent(attrs)
        assert closure == algo.closure_of_attributes(attrs)
        assert extent == algo.compute_extent(attrs)
        # The extent of a set and of its closure are the same set.
        assert extent == algo.compute_extent(closure)


def test_closure_with_extent_does_not_alias_the_context():
    context = context_from_matrix([[1, 0], [1, 1]])
    algo = NextClosure(context)
    extent, closure = algo.closure_with_extent([])
    extent.append(999)
    closure.append(999)
    assert context.objects == [0, 1]
    assert context.attributes == [0, 1]


def test_base_events_is_not_implemented():
    from algorithms.base import BaseAlgorithm

    with pytest.raises(NotImplementedError):
        next(iter(BaseAlgorithm(context_from_matrix([[1]])).events()))
