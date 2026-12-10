"""The sentence shown under the diagram at each step (PLAN.md B5).

Everything here is written for a student reading one step at a time, so it uses
the original object and attribute labels, never indices, and long sets are cut
short rather than filling the panel.
"""

from __future__ import annotations

from collections.abc import Sequence

from tracing.lattice_builder import StepDelta

#: Labels shown before a set is abbreviated.
LABEL_LIMIT = 8


def format_set(labels: Sequence[str]) -> str:
    """`{Europe, USA}`, abbreviated past `LABEL_LIMIT` entries."""
    shown = list(labels[:LABEL_LIMIT])
    hidden = len(labels) - len(shown)
    if hidden > 0:
        shown.append(f"… (+{hidden} more)")
    return "{" + ", ".join(shown) + "}"


def format_nodes(ids: Sequence[int]) -> str:
    """`#1`, `#1 and #2`, `#1, #2 and #3`."""
    marks = [f"#{i}" for i in ids]
    if len(marks) <= 1:
        return "".join(marks)
    return ", ".join(marks[:-1]) + " and " + marks[-1]


def init(
    *,
    objects: int,
    attributes: int,
    algorithm: str,
    min_support: int = 0,
    restricted: bool = False,
) -> str:
    text = (
        f"Context: {objects} objects × {attributes} attributes. "
        f"Algorithm: {algorithm}. The lattice starts empty."
    )
    if restricted:
        text += " This is a sub-context of the selected dataset."
    if min_support > 0:
        text += (
            f" Only concepts whose extent has at least {min_support} "
            f"object{'s' if min_support != 1 else ''} are shown (iceberg lattice)."
        )
    return text


def concept_found(
    delta: StepDelta, *, extent: Sequence[str], intent: Sequence[str]
) -> str:
    """Describe a concept and how it attached to what is already drawn."""
    text = (
        f"Concept #{delta.node_id} found — extent {format_set(extent)}, "
        f"intent {format_set(intent)}."
    )

    if not delta.parents and not delta.children:
        text += " It is the top concept." if delta.node_id == 0 else " It stands alone so far."
        return text

    if delta.parents:
        text += f" Inserted below {format_nodes(delta.parents)}."
    if delta.children:
        text += f" Inserted above {format_nodes(delta.children)}."
    for parent, child in delta.removed_edges:
        text += f" Edge #{parent}→#{child} replaced because #{delta.node_id} lies between them."

    return text


#: Lead-in verb per outcome, so the sentence reads as what actually happened.
VERBS = {"accepted": "Trying", "rejected": "Testing", "absorbed": "Absorbing"}


def candidate(reason: str, *, attribute: str, depth: int, outcome: str) -> str:
    """Prefix an algorithm's own explanation with where it is."""
    where = f"Depth {depth}, " if depth else ""
    verb = VERBS.get(outcome, "Testing")
    verb = verb.lower() if where else verb
    return f"{where}{verb} {attribute}. {reason}"


def done(*, concepts: int, edges: int, truncated: bool, limit_name: str = "") -> str:
    text = f"Done: {concepts} concepts, {edges} edges."
    if truncated:
        text += (
            f" Stopped early at the {limit_name} limit — this is only part of the "
            "lattice. Raise the limit, pick fewer attributes, or raise the minimum "
            "support to see a complete diagram."
        )
    return text
