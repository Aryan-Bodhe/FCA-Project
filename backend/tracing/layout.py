"""Positions for a concept lattice diagram (PLAN.md B6).

The layout is computed **once, on the final lattice**, and shipped with the
trace. Stepping then only reveals nodes that are already in their final place,
so the diagram grows instead of rearranging itself on every click -- which is
the whole point of watching a lattice get built.

Vertical placement is the same in both modes: `y` is the longest path from the
top of the diagram, so every covering edge points strictly downwards and the
drawing is as shallow as the order allows.

Horizontal placement has two modes:

``additive``  the default, after measuring both. This is the classic FCA
              *additive line diagram* (Ganter & Wille): every attribute gets a
              vector and a concept sits at the sum of the vectors of its intent,
              so concepts that share attributes line up and edges for the same
              attribute run parallel. On its own it stacks distinct concepts on
              top of each other, so nodes in a layer are then pushed apart to a
              minimum gap, keeping their order.

``layered``   generic layered-graph drawing (the ordering phase of Sugiyama):
              repeated barycentre sweeps put each node near the average position
              of its neighbours above and below. Kept as a comparison; on the
              benchmarks it produced no fewer crossings than ``additive``.

Coordinates are normalised to the unit box: x in [0, 1], y in [0, 1] with the
top concept at y = 0. The frontend scales them to the viewport.
"""

from __future__ import annotations

from collections import deque
from typing import Literal

from tracing.lattice_builder import Edge, LatticeBuilder

LayoutMode = Literal["additive", "layered"]
Position = tuple[float, float]

#: Minimum horizontal distance between two nodes of the same layer, in the units
#: used before normalisation (one "slot" wide).
MIN_GAP = 1.0

#: Barycentre passes for the ``layered`` mode; it converges after about four.
SWEEPS = 4


def compute_layout(builder: LatticeBuilder, mode: LayoutMode = "additive") -> list[Position]:
    """Positions indexed by node id, for every node in `builder`."""
    if len(builder) == 0:
        return []

    depth = depths(builder)
    layers: dict[int, list[int]] = {}
    for node, level in enumerate(depth):
        layers.setdefault(level, []).append(node)

    x = _layered_x(builder, layers) if mode == "layered" else _additive_x(builder)
    x = _spread(layers, x)

    return _normalise([(x[node], float(depth[node])) for node in range(len(builder))])


# ------------------------------------------------------------------- layering


def depths(builder: LatticeBuilder) -> list[int]:
    """Longest-path depth of each node from the top of the diagram.

    A node with no parent sits at depth 0. A truncated trace can have several of
    those (In-Close emits a concept only after its descent, so a cut-off prefix
    need not contain every superconcept); they simply share depth 0.
    """
    size = len(builder)
    depth = [0] * size
    remaining = [len(builder.parents[node]) for node in range(size)]
    queue = deque(node for node in range(size) if remaining[node] == 0)
    seen = 0

    while queue:
        node = queue.popleft()
        seen += 1
        for child in sorted(builder.children[node]):
            depth[child] = max(depth[child], depth[node] + 1)
            remaining[child] -= 1
            if remaining[child] == 0:
                queue.append(child)

    if seen != size:  # pragma: no cover - the builder keeps the graph acyclic
        raise ValueError("concept graph contains a cycle")

    return depth


# -------------------------------------------------------------------- additive


def _additive_x(builder: LatticeBuilder) -> dict[int, float]:
    """x = sum of the vectors of the attributes in the concept's intent."""
    attributes = sorted({a for node in range(len(builder)) for a in builder.intent(node)})
    count = max(len(attributes), 1)

    # Alternate outwards from the centre so that neighbouring attributes do not
    # get near-identical vectors (which would pile concepts on top of each other).
    vector: dict[int, float] = {}
    for rank, attribute in enumerate(attributes):
        step = (rank + 1) // 2
        sign = 1.0 if rank % 2 == 0 else -1.0
        vector[attribute] = sign * (step + 1) / count

    return {
        node: sum(vector[a] for a in builder.intent(node)) for node in range(len(builder))
    }


# --------------------------------------------------------------------- layered


def _layered_x(builder: LatticeBuilder, layers: dict[int, list[int]]) -> dict[int, float]:
    """x = rank inside the layer after barycentre sweeps."""
    ordering = {level: sorted(nodes, key=lambda n: (-len(builder.extent(n)), n))
                for level, nodes in layers.items()}
    rank = {node: float(i) for nodes in ordering.values() for i, node in enumerate(nodes)}
    level_of = {node: level for level, nodes in ordering.items() for node in nodes}

    def relative(node: int) -> float:
        """Rank scaled to [0, 1] so layers of different widths are comparable."""
        width = len(ordering[level_of[node]]) - 1
        return rank[node] / width if width else 0.5

    for sweep in range(SWEEPS):
        downwards = sweep % 2 == 0
        neighbours = builder.parents if downwards else builder.children
        for level in sorted(ordering, reverse=not downwards):
            ordering[level].sort(
                key=lambda n: (
                    sum(relative(x) for x in neighbours[n]) / len(neighbours[n])
                    if neighbours[n]
                    else relative(n),
                    n,
                )
            )
            for i, node in enumerate(ordering[level]):
                rank[node] = float(i)

    return rank


# ---------------------------------------------------------- spacing & scaling


def _spread(layers: dict[int, list[int]], x: dict[int, float]) -> dict[int, float]:
    """Push nodes of a layer apart to `MIN_GAP`, keeping their order, then centre
    each layer on zero so the diagram hangs symmetrically."""
    result = dict(x)

    for nodes in layers.values():
        ordered = sorted(nodes, key=lambda n: (x[n], n))
        for previous, current in zip(ordered, ordered[1:], strict=False):
            if result[current] - result[previous] < MIN_GAP:
                result[current] = result[previous] + MIN_GAP
        middle = (result[ordered[0]] + result[ordered[-1]]) / 2
        for node in ordered:
            result[node] -= middle

    return result


def _normalise(positions: list[Position]) -> list[Position]:
    """Scale into the unit box. A degenerate axis (one layer, one column)
    collapses to 0.5 so the frontend draws it centred rather than against an edge."""
    if not positions:
        return []

    xs = [x for x, _ in positions]
    ys = [y for _, y in positions]

    def scale(value: float, low: float, high: float) -> float:
        if high == low:
            return 0.5
        return round((value - low) / (high - low), 6)

    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    return [(scale(x, x_min, x_max), scale(y, y_min, y_max)) for x, y in positions]


# ---------------------------------------------------------------- diagnostics


def count_crossings(positions: list[Position], edges: set[Edge]) -> int:
    """Number of pairs of edges that cross. Used to check layout quality."""
    segments = [(positions[parent], positions[child]) for parent, child in sorted(edges)]
    crossings = 0
    for index, first in enumerate(segments):
        for second in segments[index + 1 :]:
            if _properly_intersect(first, second):
                crossings += 1
    return crossings


def minimum_separation(positions: list[Position]) -> float:
    """Closest distance between any two nodes; 0 means two nodes overlap."""
    if len(positions) < 2:
        return float("inf")
    closest = float("inf")
    for index, first in enumerate(positions):
        for second in positions[index + 1 :]:
            closest = min(closest, abs(first[0] - second[0]) + abs(first[1] - second[1]))
    return closest


def _side(a: Position, b: Position, c: Position) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _properly_intersect(
    first: tuple[Position, Position], second: tuple[Position, Position]
) -> bool:
    (p1, p2), (q1, q2) = first, second
    if {p1, p2} & {q1, q2}:  # edges meeting at a shared node do not "cross"
        return False
    d1, d2 = _side(q1, q2, p1), _side(q1, q2, p2)
    d3, d4 = _side(p1, p2, q1), _side(p1, p2, q2)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))
