"""The trace generator: events -> steps -> replayable Trace (PLAN.md B5)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import networkx as nx
import pytest

from helpers import DATA_DIR, load_context
from reference import hasse_reference
from tracing.generator import concept_steps, generate_trace
from tracing.layout import count_crossings
from tracing.registry import ALGORITHMS, UnknownAlgorithm
from tracing.replay import replay
from tracing.schema import Trace

ALGORITHM_IDS = list(ALGORITHMS)
EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "docs" / "examples"


@pytest.fixture(scope="module")
def airlines():
    return load_context("fca_airlines")


def trace_for(context, algorithm, dataset="fca_airlines", **kwargs):
    return generate_trace(context, dataset=dataset, algorithm=algorithm, **kwargs)


# ------------------------------------------------------------------ structure


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
@pytest.mark.parametrize("granularity", ["concept", "detailed"])
def test_trace_is_well_formed(airlines, algorithm, granularity):
    trace = trace_for(airlines, algorithm, granularity=granularity)

    assert [step.index for step in trace.steps] == list(range(len(trace.steps)))
    assert trace.steps[0].kind == "init"
    assert trace.steps[-1].kind == "done"
    assert trace.meta.step_count == len(trace.steps)
    assert trace.meta.algorithm == algorithm
    assert trace.meta.granularity == granularity
    # Re-validating the serialised form exercises every schema rule.
    Trace.model_validate(trace.model_dump(by_alias=True, mode="json"))


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_concept_mode_has_one_step_per_concept(airlines, algorithm):
    trace = trace_for(airlines, algorithm)

    assert len(list(concept_steps(trace))) == trace.meta.concept_count
    assert trace.meta.concept_count == 6, "airlines has 6 concepts"
    assert len(trace.steps) == trace.meta.concept_count + 2  # init + done


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_labels_come_from_the_csv(airlines, algorithm):
    trace = trace_for(airlines, algorithm)
    header = (DATA_DIR / "fca_airlines.csv").read_text().splitlines()[0]

    assert trace.meta.attributes == header.split(",")[1:]
    assert trace.meta.objects[0] == "Air_Canada"
    assert all(isinstance(label, str) for label in trace.meta.objects)


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_every_message_is_written_with_labels_not_indices(airlines, algorithm):
    trace = trace_for(airlines, algorithm, granularity="detailed")
    for step in trace.steps:
        assert step.message.strip()
    assert "Air_Canada" in trace.steps[1].message


def test_unknown_algorithm_is_rejected(airlines):
    with pytest.raises(UnknownAlgorithm, match="next_closure"):
        trace_for(airlines, "does_not_exist")


# --------------------------------------------------------------------- replay


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
@pytest.mark.parametrize(
    "dataset", ["fca_airlines", "fca_benchmark_20x12", "fca_benchmark_40x20"]
)
def test_replaying_the_ops_rebuilds_the_real_hasse_diagram(algorithm, dataset):
    """The end state must equal an independent transitive reduction, so the
    diagram a student ends up with is the genuine concept lattice."""
    context = load_context(dataset)
    trace = trace_for(context, algorithm, dataset=dataset, max_concepts=2000)

    final = replay(trace)
    assert len(final.nodes) == trace.meta.concept_count
    assert not trace.meta.truncated

    extents = [extent for extent, _ in final.nodes.values()]
    edges_by_extent = {
        (final.nodes[p][0], final.nodes[c][0]) for p, c in final.edges
    }
    assert edges_by_extent == hasse_reference(extents)
    assert nx.is_directed_acyclic_graph(nx.DiGraph(sorted(final.edges)))


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_every_prefix_replays_cleanly(airlines, algorithm):
    """Back/Next in the UI replays prefixes; none of them may be invalid."""
    trace = trace_for(airlines, algorithm, granularity="detailed")
    for upto in range(len(trace.steps)):
        state = replay(trace, upto)
        for parent, child in state.edges:
            assert parent in state.nodes and child in state.nodes
            assert state.nodes[child][0] < state.nodes[parent][0], "child extent is smaller"


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_candidate_steps_never_change_the_graph(airlines, algorithm):
    trace = trace_for(airlines, algorithm, granularity="detailed")
    for step in trace.steps:
        if step.kind in ("candidate", "reject"):
            assert step.ops == []
            assert step.algo is not None
            assert step.algo.reason
        else:
            assert step.algo is None


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_detailed_mode_finds_the_same_concepts(airlines, algorithm):
    plain = trace_for(airlines, algorithm)
    detailed = trace_for(airlines, algorithm, granularity="detailed")

    assert plain.meta.concept_count == detailed.meta.concept_count
    assert replay(plain).edges == replay(detailed).edges
    assert plain.layout == detailed.layout


# --------------------------------------------------------------------- layout


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_layout_covers_every_node(airlines, algorithm):
    trace = trace_for(airlines, algorithm)
    assert trace.layout is not None
    assert len(trace.layout) == trace.meta.concept_count
    assert count_crossings(trace.layout, replay(trace).edges) == 0


def test_layout_mode_is_recorded_and_applied(airlines):
    additive = trace_for(airlines, "in_close", layout_mode="additive")
    layered = trace_for(airlines, "in_close", layout_mode="layered")

    assert additive.meta.layout_mode == "additive"
    assert layered.meta.layout_mode == "layered"


# ----------------------------------------------------------------- truncation


def test_concept_cap_truncates_without_failing():
    trace = trace_for(
        load_context("fca_benchmark_20x12"),
        "next_closure",
        dataset="fca_benchmark_20x12",
        max_concepts=3,
    )

    assert trace.meta.truncated
    assert trace.meta.concept_count == 3
    assert trace.steps[-1].kind == "done"
    assert "Stopped early" in trace.steps[-1].message
    assert len(replay(trace).nodes) == 3
    assert trace.layout is not None and len(trace.layout) == 3


def test_step_cap_truncates_without_failing():
    trace = trace_for(
        load_context("fca_benchmark_20x12"),
        "close_by_one",
        dataset="fca_benchmark_20x12",
        granularity="detailed",
        max_steps=12,
    )

    assert trace.meta.truncated
    assert len(trace.steps) <= 12
    assert trace.steps[-1].kind == "done"
    Trace.model_validate(trace.model_dump(by_alias=True, mode="json"))


def test_caps_are_clamped_to_the_hard_limits(airlines):
    trace = trace_for(airlines, "in_close", max_concepts=10**9, max_steps=10**9)
    assert trace.meta.max_concepts == 2000
    assert trace.meta.max_steps == 200_000


def test_the_exploding_benchmark_stays_bounded():
    """100x50 has 32,669 concepts. The default caps must contain it."""
    trace = trace_for(
        load_context("fca_benchmark_100x50"),
        "in_close",
        dataset="fca_benchmark_100x50",
    )

    assert trace.meta.truncated
    assert trace.meta.concept_count == 500
    assert len(trace.layout) == 500


# ------------------------------------------------------------- minimum support


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_min_support_keeps_only_large_extents(algorithm):
    context = load_context("fca_benchmark_20x12")
    full = trace_for(context, algorithm, dataset="fca_benchmark_20x12")
    iceberg = trace_for(context, algorithm, dataset="fca_benchmark_20x12", min_support=6)

    assert 0 < iceberg.meta.concept_count < full.meta.concept_count
    assert iceberg.meta.min_support == 6
    for extent, _ in replay(iceberg).nodes.values():
        assert len(extent) >= 6
    assert "iceberg" in iceberg.steps[0].message


def test_min_support_still_yields_a_connected_diagram():
    context = load_context("fca_benchmark_20x12")
    trace = trace_for(context, "in_close", dataset="fca_benchmark_20x12", min_support=4)
    state = replay(trace)

    graph = nx.Graph(sorted(state.edges))
    graph.add_nodes_from(state.nodes)
    assert nx.number_connected_components(graph) == 1


# ------------------------------------------------------------- golden fixtures


def example_names():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from make_example_traces import EXAMPLES

    return EXAMPLES


@pytest.mark.parametrize(
    "name, dataset, algorithm, granularity",
    example_names(),
    ids=[e[0] for e in example_names()],
)
def test_committed_examples_are_up_to_date(name, dataset, algorithm, granularity):
    """`backend/scripts/make_example_traces.py` output must match what is in git,
    so trace changes show up as a reviewable diff."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from make_example_traces import build, serialise

    path = EXAMPLES_DIR / f"{name}.json"
    assert path.exists(), "missing example; run make_example_traces.py"
    assert path.read_text() == serialise(build(dataset, algorithm, granularity)), (
        f"{path.name} is stale -- rerun backend/scripts/make_example_traces.py"
    )


@pytest.mark.parametrize("path", sorted(EXAMPLES_DIR.glob("*.json")), ids=lambda p: p.name)
def test_every_committed_example_validates_and_replays(path):
    trace = Trace.model_validate(json.loads(path.read_text()))
    state = replay(trace)

    assert len(state.nodes) == trace.meta.concept_count
    if trace.layout is not None:
        assert len(trace.layout) == trace.meta.concept_count


def test_generation_is_deterministic(airlines):
    first = trace_for(airlines, "close_by_one", granularity="detailed")
    second = trace_for(airlines, "close_by_one", granularity="detailed")
    assert first.model_dump() == second.model_dump()


# -------------------------------------------------------------------- outcomes


def test_absorbed_is_not_reported_as_a_rejection(airlines):
    """In-Close absorbing an attribute into the closure is progress, not a
    failed candidate; the step kind and the wording must both say so."""
    trace = trace_for(airlines, "in_close", granularity="detailed")
    absorbed = [s for s in trace.steps if s.algo and s.algo.outcome == "absorbed"]

    assert absorbed, "In-Close on airlines absorbs attributes"
    for step in absorbed:
        assert step.kind == "candidate"
        assert step.algo.accepted is False
        assert "absorbing" in step.message.lower()
        assert "reject" not in step.message.lower()


@pytest.mark.parametrize("algorithm", ALGORITHM_IDS)
def test_step_kind_matches_the_outcome(airlines, algorithm):
    trace = trace_for(airlines, algorithm, granularity="detailed")
    for step in trace.steps:
        if step.algo is None:
            continue
        assert step.algo.accepted == (step.algo.outcome == "accepted")
        assert step.kind == ("reject" if step.algo.outcome == "rejected" else "candidate")


def test_only_in_close_absorbs(airlines):
    for algorithm in ("next_closure", "close_by_one"):
        trace = trace_for(airlines, algorithm, granularity="detailed")
        assert not [s for s in trace.steps if s.algo and s.algo.outcome == "absorbed"]
