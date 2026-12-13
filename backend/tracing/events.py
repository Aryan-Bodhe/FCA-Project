"""Internal event stream emitted by the enumeration algorithms (PLAN.md B3/B4).

These are plain dataclasses, deliberately *not* Pydantic: they are the internal
hand-off from `algorithms/` to `tracing/generator.py`, which converts them into
the public `tracing.schema` models. Everything here is in **integer indices**
(the normalised form of `FormalContext`), before any label remapping.

Two kinds of event:

* `ConceptEvent` — a formal concept was discovered. Emitted at every
  granularity; the stream of these is exactly what `run()` yields.
* `CandidateEvent` — the algorithm tested one attribute and decided something.
  Only emitted when `events(detail=True)`, because building one object per
  tested candidate is what makes a detailed trace expensive.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

#: What happened to a tested candidate attribute.
#:
#: ``accepted``  the candidate passed the algorithm's canonicity test; a concept
#:               follows (immediately for NextClosure / Close-by-One, after the
#:               recursive descent for In-Close).
#: ``rejected``  the candidate failed the test and is discarded.
#: ``absorbed``  In-Close only: the attribute does not shrink the current extent,
#:               so it joins the intent as part of the closure without ever
#:               creating a concept of its own.
Outcome = Literal["accepted", "rejected", "absorbed"]


@dataclass(frozen=True)
class ConceptEvent:
    """A discovered formal concept, as integer indices.

    `extent` and `intent` are sorted ascending. `depth` is the recursion depth
    for Close-by-One / In-Close and 0 for NextClosure.
    """

    extent: tuple[int, ...]
    intent: tuple[int, ...]
    depth: int = 0


@dataclass(frozen=True)
class CandidateEvent:
    """One attribute tested by the algorithm, and the verdict."""

    depth: int
    attribute: int
    candidate_intent: tuple[int, ...]
    outcome: Outcome
    reason: str
    candidate_extent: tuple[int, ...] | None = None
    closure: tuple[int, ...] | None = None

    @property
    def accepted(self) -> bool:
        return self.outcome == "accepted"


AlgoEvent = ConceptEvent | CandidateEvent
