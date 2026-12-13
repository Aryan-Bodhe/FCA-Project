"""Turn an algorithm run into a replayable `Trace` (PLAN.md B5).

    events()  ->  min-support filter  ->  LatticeBuilder  ->  Step[]  ->  Trace

Each discovered concept becomes one `concept_found` step carrying the graph ops
that insert it, so the frontend can replay ops `0..k` to get exactly the diagram
as it looked at step `k`. In `detailed` granularity every attribute the algorithm
tests also becomes a step -- with no ops, because testing a candidate changes
nothing on screen, only the explanation and the highlight.

Caps are not errors: hitting one returns a partial trace with `truncated` set, so
a context that explodes still shows the first few hundred concepts instead of
failing.
"""

from __future__ import annotations

from collections.abc import Iterator

from models import FormalContext
from tracing import messages
from tracing.context_tools import (
    DEFAULT_MAX_CONCEPTS,
    DEFAULT_MAX_STEPS,
    HARD_MAX_CONCEPTS,
    HARD_MAX_STEPS,
)
from tracing.events import CandidateEvent, ConceptEvent
from tracing.lattice_builder import LatticeBuilder, StepDelta
from tracing.layout import compute_layout
from tracing.registry import get as get_algorithm
from tracing.schema import (
    AlgoInfo,
    Focus,
    Granularity,
    LayoutMode,
    Meta,
    Step,
    Trace,
)


def generate_trace(
    context: FormalContext,
    *,
    dataset: str,
    algorithm: str,
    granularity: Granularity = "concept",
    max_concepts: int = DEFAULT_MAX_CONCEPTS,
    max_steps: int = DEFAULT_MAX_STEPS,
    min_support: int = 0,
    layout_mode: LayoutMode = "additive",
    restricted: bool = False,
) -> Trace:
    """Build the full step-by-step trace for one (context, algorithm) pair."""
    info = get_algorithm(algorithm)
    max_concepts = max(1, min(max_concepts, HARD_MAX_CONCEPTS))
    max_steps = max(2, min(max_steps, HARD_MAX_STEPS))
    detail = granularity == "detailed"

    objects = [str(context.object_map[i]) for i in context.objects]
    attributes = [str(context.attribute_map[i]) for i in context.attributes]

    builder = LatticeBuilder()
    steps: list[Step] = [
        Step(
            index=0,
            kind="init",
            message=messages.init(
                objects=len(objects),
                attributes=len(attributes),
                algorithm=info.name,
                min_support=min_support,
                restricted=restricted,
            ),
        )
    ]

    truncated = False
    limit_name = ""

    for event in info.algorithm(context).events(detail=detail):
        # Leave room for the closing `done` step.
        if len(steps) >= max_steps - 1:
            truncated, limit_name = True, "step"
            break

        if isinstance(event, ConceptEvent):
            if min_support > 0 and len(event.extent) < min_support:
                continue
            if len(builder) >= max_concepts:
                truncated, limit_name = True, "concept"
                break
            steps.append(_concept_step(len(steps), builder, event, objects, attributes))
        else:
            steps.append(_candidate_step(len(steps), builder, event, attributes))

    steps.append(
        Step(
            index=len(steps),
            kind="done",
            message=messages.done(
                concepts=len(builder),
                edges=len(builder.edges),
                truncated=truncated,
                limit_name=limit_name,
            ),
        )
    )

    return Trace(
        meta=Meta(
            dataset=dataset,
            algorithm=info.id,
            granularity=granularity,
            objects=objects,
            attributes=attributes,
            concept_count=len(builder),
            step_count=len(steps),
            truncated=truncated,
            max_concepts=max_concepts,
            max_steps=max_steps,
            min_support=min_support,
            layout_mode=layout_mode,
        ),
        steps=steps,
        layout=compute_layout(builder, layout_mode),
    )


# ------------------------------------------------------------------- one step


def _concept_step(
    index: int,
    builder: LatticeBuilder,
    event: ConceptEvent,
    objects: list[str],
    attributes: list[str],
) -> Step:
    delta: StepDelta = builder.add(event.extent, event.intent)

    return Step(
        index=index,
        kind="concept_found",
        message=messages.concept_found(
            delta,
            extent=[objects[i] for i in sorted(delta.extent)],
            intent=[attributes[i] for i in sorted(delta.intent)],
        ),
        ops=delta.ops(),
        focus=Focus(
            nodes=[delta.node_id],
            added_edges=list(delta.added_edges),
            removed_edges=list(delta.removed_edges),
        ),
    )


def _candidate_step(
    index: int,
    builder: LatticeBuilder,
    event: CandidateEvent,
    attributes: list[str],
) -> Step:
    # If the candidate's extent is already on screen, point at that node: the
    # algorithm is re-deriving a concept it has met before.
    existing = (
        builder.node_id_of(event.candidate_extent)
        if event.candidate_extent is not None
        else None
    )

    return Step(
        index=index,
        # Only a real rejection is a "reject" step; an absorbed attribute is
        # progress, it just does not create a concept.
        kind="reject" if event.outcome == "rejected" else "candidate",
        message=messages.candidate(
            event.reason,
            attribute=attributes[event.attribute],
            depth=event.depth,
            outcome=event.outcome,
        ),
        focus=Focus(nodes=[existing] if existing is not None else []),
        algo=AlgoInfo(
            depth=event.depth,
            attribute=event.attribute,
            candidate_intent=list(event.candidate_intent),
            candidate_extent=(
                list(event.candidate_extent) if event.candidate_extent is not None else None
            ),
            closure=list(event.closure) if event.closure is not None else None,
            outcome=event.outcome,
            accepted=event.accepted,
            reason=event.reason,
        ),
    )


# ------------------------------------------------------------------ utilities


def concept_steps(trace: Trace) -> Iterator[Step]:
    """Only the steps where a concept appeared (what 'Next concept' jumps to)."""
    return (step for step in trace.steps if step.kind == "concept_found")
