"""Loading, validating and shrinking formal contexts (PLAN.md B7).

Concept lattices grow exponentially: `data/fca_benchmark_100x50.csv` (100 objects
x 50 attributes, 34% dense) has 32,669 concepts and 19k edges at 5,000 of them.
Enumerating that takes seconds, but no one can read the diagram, so the answer is
not a bigger renderer -- it is a smaller context. This module provides the three
ways out, all of which keep the result a genuine lattice diagram:

* `restrict()`  -- a **sub-context**: keep only the chosen objects/attributes.
* `min_support` -- an **iceberg lattice**: keep only concepts whose extent has at
  least `k` objects. Because extents only grow as you move up, that set is an
  order filter of the lattice (upward closed, closed under joins), so what is
  drawn is the top slice of the real lattice rather than an arbitrary subgraph.
* caps        -- stop after `max_concepts` and mark the trace `truncated`.

`validate_frame()` is the single gate every context passes through, whether it
came from `data/*.csv` or from a user upload.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import pandas as pd

from algorithms import InClose
from models import FormalContext
from tracing.events import ConceptEvent

# --------------------------------------------------------------------- limits

MAX_OBJECTS = 200
MAX_ATTRIBUTES = 50
MAX_UPLOAD_BYTES = 1_000_000

DEFAULT_MAX_CONCEPTS = 500
HARD_MAX_CONCEPTS = 2_000
DEFAULT_MAX_STEPS = 20_000
HARD_MAX_STEPS = 200_000


class ContextError(ValueError):
    """An input context is unusable. The API maps this to HTTP 422."""


# ----------------------------------------------------------------- validation


def validate_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Check a cross-table and return it as a clean 0/1 integer frame.

    The expected shape is the one every file in `data/` uses: first CSV column is
    the object identifier (so `index_col=0`), every remaining column is a Boolean
    attribute. Raises `ContextError` with a message meant to be shown to a user.
    """
    if frame.shape[0] == 0 or frame.shape[1] == 0:
        raise ContextError(
            "The table is empty. Expected a first column of object names and at "
            "least one attribute column of 0/1 values."
        )

    if frame.shape[0] > MAX_OBJECTS:
        raise ContextError(
            f"Too many objects: {frame.shape[0]} rows, the limit is {MAX_OBJECTS}. "
            "Concept lattices grow exponentially; use a smaller sample."
        )
    if frame.shape[1] > MAX_ATTRIBUTES:
        raise ContextError(
            f"Too many attributes: {frame.shape[1]} columns, the limit is "
            f"{MAX_ATTRIBUTES}. Attributes drive the growth even more than objects."
        )

    objects = [str(label) for label in frame.index]
    attributes = [str(label) for label in frame.columns]

    for kind, labels in (("object", objects), ("attribute", attributes)):
        if any(not label.strip() or label.startswith("Unnamed:") for label in labels):
            raise ContextError(f"Every {kind} needs a non-empty name.")
        duplicates = sorted({label for label in labels if labels.count(label) > 1})
        if duplicates:
            raise ContextError(
                f"Duplicate {kind} names: {', '.join(duplicates[:5])}. Names must be unique."
            )

    if frame.isna().to_numpy().any():
        raise ContextError(
            "The table has empty cells. Every object/attribute cell must be 0 or 1 "
            "(check for rows with a different number of commas)."
        )

    numeric = frame.apply(pd.to_numeric, errors="coerce")
    if numeric.isna().to_numpy().any():
        bad_columns = [
            str(column) for column in frame.columns if numeric[column].isna().any()
        ]
        raise ContextError(
            f"Non-numeric values in column(s): {', '.join(bad_columns[:5])}. "
            "Cells must be 0 or 1."
        )

    values = set(pd.unique(numeric.to_numpy().ravel()).tolist())
    if not values <= {0, 1}:
        offending = sorted(values - {0, 1})[:5]
        raise ContextError(
            f"Cells must be 0 or 1, found: {', '.join(str(v) for v in offending)}. "
            "Many-valued data has to be scaled into Boolean attributes first."
        )

    clean = numeric.astype(int)
    clean.index = objects
    clean.columns = attributes
    return clean


def parse_csv(text: str) -> pd.DataFrame:
    """Parse uploaded CSV text into a validated 0/1 frame."""
    import csv
    from io import StringIO

    if len(text.encode("utf-8")) > MAX_UPLOAD_BYTES:
        raise ContextError(f"File is larger than {MAX_UPLOAD_BYTES // 1000} kB.")
    if not text.strip():
        raise ContextError("The file is empty.")

    # pandas silently renames duplicate columns ("a", "a.1"), which would quietly
    # turn one repeated attribute into two different ones. Check the real header.
    header = next(csv.reader(StringIO(text)), [])
    names = [name.strip() for name in header[1:]]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ContextError(
            f"Duplicate attribute names: {', '.join(duplicates[:5])}. Names must be unique."
        )

    try:
        frame = pd.read_csv(StringIO(text), index_col=0)
    except Exception as error:  # pragma: no cover - pandas raises many types
        raise ContextError(f"Could not read the file as CSV: {error}") from error

    return validate_frame(frame)


# ---------------------------------------------------------------- sub-context


def restrict(
    frame: pd.DataFrame,
    objects: Iterable[str] | None = None,
    attributes: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Keep only the named objects/attributes, in the original order.

    Works on the DataFrame, before `FormalContext.from_pandas`, so index/column
    label maps stay consistent and nothing in `models/` has to change.
    `None` means "keep all".
    """
    result = frame

    if objects is not None:
        wanted = set(objects)
        unknown = wanted - set(result.index)
        if unknown:
            raise ContextError(f"Unknown object(s): {', '.join(sorted(unknown)[:5])}")
        result = result.loc[[o for o in result.index if o in wanted]]

    if attributes is not None:
        wanted = set(attributes)
        unknown = wanted - set(result.columns)
        if unknown:
            raise ContextError(f"Unknown attribute(s): {', '.join(sorted(unknown)[:5])}")
        result = result[[a for a in result.columns if a in wanted]]

    if result.shape[0] == 0 or result.shape[1] == 0:
        raise ContextError("The selection leaves no objects or no attributes.")

    return result


# ------------------------------------------------------------- iceberg filter


def above_support(
    events: Iterable[ConceptEvent], min_support: int
) -> Iterator[ConceptEvent]:
    """Keep concepts with at least `min_support` objects in their extent.

    The surviving set is an order filter of the concept lattice, so its Hasse
    diagram is the top slice of the real one. (In-Close can prune these branches
    during enumeration; here they are filtered afterwards, which keeps the
    algorithms untouched and is fast enough under the concept caps.)
    """
    if min_support <= 0:
        yield from events
        return
    for event in events:
        if len(event.extent) >= min_support:
            yield event


# ------------------------------------------------------------------ estimates


@dataclass(frozen=True)
class Estimate:
    """How big the lattice for a context would be."""

    concept_count: int
    hit_cap: bool  # True => there are MORE than `concept_count` concepts

    @property
    def exact(self) -> bool:
        return not self.hit_cap


def count_concepts(
    context: FormalContext, cap: int = HARD_MAX_CONCEPTS, min_support: int = 0
) -> Estimate:
    """Count concepts, stopping once `cap` is exceeded.

    Cheap enough to call before every trace: In-Close reaches 2,000 concepts on
    the 100x50 benchmark in well under a second, and this never materialises the
    lattice or the trace.
    """
    count = 0
    stream = above_support(
        (e for e in InClose(context).events(detail=False) if isinstance(e, ConceptEvent)),
        min_support,
    )
    for _ in stream:
        count += 1
        if count > cap:
            return Estimate(cap, hit_cap=True)
    return Estimate(count, hit_cap=False)


def context_from_frame(frame: pd.DataFrame) -> FormalContext:
    """`FormalContext` from an already-validated frame."""
    return FormalContext.from_pandas(frame)
