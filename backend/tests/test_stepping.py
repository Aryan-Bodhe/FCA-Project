"""What a person does with the finished tool: press Next to the end, then Back
to the start, on every algorithm and both granularities.

`test_generator.py` checks that a trace is well formed and that its ops rebuild
the right diagram. This checks the property that stepping depends on and that
nothing else asserts: that the view at step k is the same whichever direction
you arrived from, and that it only ever grows.
"""

from __future__ import annotations

import pytest

from helpers import load_context
from tracing.generator import generate_trace
from tracing.registry import ALGORITHMS
from tracing.replay import replay

ALGORITHM_IDS = list(ALGORITHMS)
DATASETS = ["fca_airlines", "fca_benchmark_20x12"]
GRANULARITIES = ["concept", "detailed"]


@pytest.fixture(scope="module")
def traces():
    """Every combination a user can select, generated once."""
    return {
        (dataset, algorithm, granularity): generate_trace(
            load_context(dataset),
            dataset=dataset,
            algorithm=algorithm,
            granularity=granularity,
        )
        for dataset in DATASETS
        for algorithm in ALGORITHM_IDS
        for granularity in GRANULARITIES
    }


def combinations():
    return [
        pytest.param(d, a, g, id=f"{d}-{a}-{g}")
        for d in DATASETS
        for a in ALGORITHM_IDS
        for g in GRANULARITIES
    ]


@pytest.mark.parametrize(("dataset", "algorithm", "granularity"), combinations())
def test_back_retraces_next_exactly(traces, dataset, algorithm, granularity):
    """Step to the end, then all the way back: the same view at every step."""
    trace = traces[dataset, algorithm, granularity]

    forward = [replay(trace, upto=k) for k in range(trace.meta.step_count)]
    backward = [replay(trace, upto=k) for k in reversed(range(trace.meta.step_count))]
    backward.reverse()

    for k, (there, back) in enumerate(zip(forward, backward, strict=True)):
        assert there.nodes == back.nodes, f"different nodes at step {k}"
        assert there.edges == back.edges, f"different edges at step {k}"


@pytest.mark.parametrize(("dataset", "algorithm", "granularity"), combinations())
def test_concepts_appear_one_at_a_time_and_never_vanish(
    traces, dataset, algorithm, granularity
):
    """The whole premise of the tool: it is a construction, not a slideshow."""
    trace = traces[dataset, algorithm, granularity]
    sizes = [len(replay(trace, upto=k).nodes) for k in range(trace.meta.step_count)]

    assert sizes[0] == 0, "the lattice starts empty"
    assert sizes[-1] == trace.meta.concept_count
    # sizes[1:] is deliberately one shorter: these are consecutive pairs.
    for k, (before, after) in enumerate(zip(sizes, sizes[1:], strict=False), start=1):
        assert after - before in (0, 1), f"step {k} changed the count by {after - before}"


@pytest.mark.parametrize(("dataset", "algorithm", "granularity"), combinations())
def test_a_node_keeps_its_concept_for_the_whole_run(
    traces, dataset, algorithm, granularity
):
    """Positions are assigned by node id once, for the finished lattice, so a
    node that changed what it meant part-way through would be drawn in the
    wrong place."""
    trace = traces[dataset, algorithm, granularity]

    seen: dict[int, tuple] = {}
    for k in range(trace.meta.step_count):
        for node, concept in replay(trace, upto=k).nodes.items():
            assert seen.setdefault(node, concept) == concept, f"node {node} changed at step {k}"


@pytest.mark.parametrize(
    ("dataset", "algorithm"),
    [(d, a) for d in DATASETS for a in ALGORITHM_IDS],
)
def test_every_rejection_explains_itself(traces, dataset, algorithm):
    """A rejected candidate with no reason is a dead end for a student."""
    trace = traces[dataset, algorithm, "detailed"]
    rejections = [step for step in trace.steps if step.kind == "reject"]

    assert rejections, "detailed mode should show rejected candidates"
    for step in rejections:
        assert step.algo is not None
        assert step.algo.reason.strip(), f"step {step.index} rejects without saying why"
        assert step.message.strip()


@pytest.mark.parametrize(("dataset", "algorithm", "granularity"), combinations())
def test_positions_exist_for_every_concept(traces, dataset, algorithm, granularity):
    trace = traces[dataset, algorithm, granularity]

    assert trace.layout is not None
    assert len(trace.layout) == trace.meta.concept_count
