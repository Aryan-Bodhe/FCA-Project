"""Pydantic models for the trace contract (PLAN.md §3).

JSON uses camelCase (aliases); Python uses snake_case. Construct with either
name (`populate_by_name=True`); serialise with `by_alias=True`.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel

AlgorithmId = Literal["next_closure", "close_by_one", "in_close", "lcm"]
Granularity = Literal["concept", "detailed"]
StepKind = Literal["init", "concept_found", "candidate", "reject", "done"]

#: What the algorithm decided about a tested attribute. `absorbed` is In-Close's
#: case: the attribute does not shrink the extent, so it joins the intent as part
#: of the closure without creating a concept -- neither an acceptance nor a
#: rejection, and the UI colours it differently.
Outcome = Literal["accepted", "rejected", "absorbed"]
LayoutMode = Literal["additive", "layered"]

#: (x, y) in the unit box, y = 0 at the top concept.
Position = tuple[float, float]


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="forbid",
    )


# --------------------------------------------------------------------------- ops


class AddNode(CamelModel):
    """New concept. `extent`/`intent` are FULL index arrays, sorted ascending."""

    op: Literal["add_node"] = "add_node"
    id: int
    extent: list[int]
    intent: list[int]


class AddEdge(CamelModel):
    """Hasse edge; `source` is the PARENT (superconcept, larger extent)."""

    op: Literal["add_edge"] = "add_edge"
    source: int
    target: int


class RemoveEdge(CamelModel):
    op: Literal["remove_edge"] = "remove_edge"
    source: int
    target: int


GraphOp = Annotated[AddNode | AddEdge | RemoveEdge, Field(discriminator="op")]


# ------------------------------------------------------------------------- steps


class Focus(CamelModel):
    """What the UI should highlight for this step."""

    nodes: list[int] = Field(default_factory=list)
    added_edges: list[tuple[int, int]] = Field(default_factory=list)
    removed_edges: list[tuple[int, int]] = Field(default_factory=list)


class AlgoInfo(CamelModel):
    """Algorithm-internal detail; only present in `detailed` granularity."""

    depth: int = 0
    attribute: int | None = None
    candidate_intent: list[int] = Field(default_factory=list)
    candidate_extent: list[int] | None = None
    closure: list[int] | None = None
    outcome: Outcome = "accepted"
    accepted: bool
    reason: str = ""


class Step(CamelModel):
    index: int
    kind: StepKind
    message: str
    ops: list[GraphOp] = Field(default_factory=list)
    focus: Focus = Field(default_factory=Focus)
    algo: AlgoInfo | None = None


# -------------------------------------------------------------------------- trace


class Meta(CamelModel):
    dataset: str
    algorithm: AlgorithmId
    granularity: Granularity
    objects: list[str]
    attributes: list[str]
    concept_count: int
    step_count: int
    truncated: bool = False
    max_concepts: int
    max_steps: int
    min_support: int = 0
    layout_mode: LayoutMode = "additive"


class Trace(CamelModel):
    version: Literal[1] = 1
    meta: Meta
    steps: list[Step]

    #: Final position of every node, indexed by node id. Computed once on the
    #: finished lattice so that stepping only reveals nodes instead of moving
    #: them. Optional: a hand-written trace may omit it.
    layout: list[Position] | None = None

    @model_validator(mode="after")
    def _check_structure(self) -> Trace:
        steps = self.steps
        if not steps:
            raise ValueError("a trace needs at least an 'init' and a 'done' step")
        for i, step in enumerate(steps):
            if step.index != i:
                raise ValueError(f"steps[{i}].index is {step.index}, expected {i}")
        if steps[0].kind != "init":
            raise ValueError("first step must have kind 'init'")
        if steps[-1].kind != "done":
            raise ValueError("last step must have kind 'done'")
        if self.meta.step_count != len(steps):
            raise ValueError(
                f"meta.stepCount is {self.meta.step_count} but there are {len(steps)} steps"
            )
        n_concepts = sum(1 for s in steps for op in s.ops if op.op == "add_node")
        if self.meta.concept_count != n_concepts:
            raise ValueError(
                f"meta.conceptCount is {self.meta.concept_count} but ops add {n_concepts} nodes"
            )
        if self.layout is not None and len(self.layout) != n_concepts:
            raise ValueError(
                f"layout has {len(self.layout)} positions but there are {n_concepts} concepts"
            )
        return self
