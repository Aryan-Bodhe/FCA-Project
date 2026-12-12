"""What an enumeration cost, counted in units that do not depend on the machine.

Wall-clock time is what people ask for and the least useful thing to compare:
it moves with the laptop, the interpreter and whatever else is running. These
counters do not. Two of them are the ones worth reading:

``cells``
    Lookups of ``relations[g][m]`` -- every time the algorithm asks "does this
    object have this attribute?". The elementary step of every algorithm here.
``list_ops``
    Elements walked by the set and list operations built *around* those
    lookups: intersecting two extents, testing a prefix. Counted because
    without it the comparison lies. In-Close touches more cells than
    Close-by-One on the benchmarks and still finishes sooner, and the reason is
    here: Close-by-One wraps a full intersection around every derivation.
    ``work`` is the sum, and it is the number that tracks wall-clock.
``closures``
    Closure computations. This is the measure of *algorithmic* quality: how
    many times the algorithm had to close a candidate to find out whether it
    was new. The theoretical work on Close-by-One is about driving this down.

The rest describe the search rather than its cost: how many candidates were
tested, how many of those were thrown away, how many were absorbed into an
intent without producing a concept (In-Close only), and how deep the recursion
went -- which is the space signature, since NextClosure recurses not at all and
the depth-first algorithms hold one intent per level.

A note on ``closures``, because the number surprises people: it counts *full*
closures, ``A''`` computed from the whole object set. In-Close computes exactly
one, at the root, and then works by intersecting extents instead. That is not a
measuring error, it is what In-Close is for, and it is why ``cells`` -- which
every algorithm pays in the same coin -- is the one to compare across rows.

Counters accumulate as the generator runs (``events()`` is lazy), so read them
only after the stream is exhausted.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Cost:
    """Mutable tally owned by one algorithm instance."""

    cells: int = 0
    list_ops: int = 0
    closures: int = 0
    candidates: int = 0
    rejected: int = 0
    absorbed: int = 0
    max_depth: int = 0
    concepts: int = 0

    @property
    def work(self) -> int:
        """Total elementary operations: the one number to compare across rows."""
        return self.cells + self.list_ops

    def deepen(self, depth: int) -> None:
        if depth > self.max_depth:
            self.max_depth = depth
