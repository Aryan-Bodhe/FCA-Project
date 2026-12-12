"""LCM (Uno, Kiyomi & Arimura, 2004): ppc-extension with occurrence deliver."""

from collections.abc import Iterator

from algorithms.base import BaseAlgorithm, FormalConcept
from tracing.events import AlgoEvent, CandidateEvent, ConceptEvent


class LCM(BaseAlgorithm):
    """The FIMI 2004 winner, read as a concept enumerator.

    LCM extends a closed set `P` by an attribute `i` and keeps the result only
    when the closure adds nothing before `i` -- a *prefix-preserving closure
    extension*, ppc for short. That is the same test Close-by-One makes, and it
    builds the same search tree in the same order. Nothing here will look
    different on screen.

    The difference is the price of a node, and it is the whole point of the
    algorithm:

    * **Conditional database.** Close-by-One closes each candidate from
      scratch, starting from every object in the context. LCM never looks
      outside the current extent, because the extent of `P + i` is the current
      extent intersected with `i`'s. Deeper in the tree, where extents are
      small, that is most of the work gone.
    * **Occurrence deliver.** The closure of an extent is "which attributes
      does every object in it have?". LCM answers that for all attributes in
      one sweep of the extent, counting as it goes, instead of deriving each
      attribute separately.

    So LCM is the row of the metrics table to read against Close-by-One: same
    concepts, same order, same candidates tested, far fewer cells touched. It
    is a demonstration that the modern winner won on data structures rather
    than on a better search.

    `events()` is the implementation and `run()` wraps it.
    """

    def _closure_of(self, extent: list[int]) -> list[int]:
        """Occurrence deliver: the intent of `extent`, in one sweep over it.

        An attribute is in the intent when its count reaches the extent's size.
        An empty extent leaves every count at zero, which equals its size, so
        the intent is every attribute -- the right answer, and the same one
        `compute_intent([])` gives.
        """
        attributes = self.context.attributes
        relations = self.context.relations
        counts = [0] * len(attributes)

        for g in extent:
            row = relations[g]
            for m in attributes:
                if row[m]:
                    counts[m] += 1

        self.cost.cells += len(extent) * len(attributes)
        self.cost.list_ops += len(attributes)
        self.cost.closures += 1
        size = len(extent)
        return [m for m in attributes if counts[m] == size]

    def _events(
        self, extent: list[int], intent: list[int], start: int, depth: int, detail: bool
    ) -> Iterator[AlgoEvent]:
        self.cost.deepen(depth)
        relations = self.context.relations

        for i in range(start, len(self.context.attributes)):
            if i in intent:
                continue

            self.cost.candidates += 1

            # The conditional database: only the objects already in the extent
            # can survive, so only they are examined.
            new_extent = [g for g in extent if relations[g][i]]
            self.cost.cells += len(extent)

            closure = self._closure_of(new_extent)

            # ppc test: the closure must not reach back before `i`.
            self.cost.list_ops += len(intent) + len(closure)
            prefix = [m for m in intent if m < i]
            new_prefix = [m for m in closure if m < i]
            is_ppc = prefix == new_prefix
            if not is_ppc:
                self.cost.rejected += 1

            if detail:
                label = self.attribute_label(i)
                if is_ppc:
                    reason = (
                        f"Restricting the extent to the objects that have {label} leaves "
                        f"{self.format_objects(new_extent)}. One sweep of those objects "
                        f"gives the closure {self.format_attributes(closure)}, which adds "
                        f"nothing before {label}, so this is a prefix-preserving extension "
                        f"and the concept belongs to this branch."
                    )
                else:
                    added = sorted(set(new_prefix) - set(prefix))
                    reason = (
                        f"Restricting the extent to the objects that have {label} leaves "
                        f"{self.format_objects(new_extent)}, whose closure pulls in "
                        f"{self.format_attributes(added)}, from before {label}. The prefix "
                        f"is not preserved, so another branch owns this concept."
                    )
                yield CandidateEvent(
                    depth=depth,
                    attribute=i,
                    candidate_intent=tuple(sorted(intent + [i])),
                    candidate_extent=tuple(new_extent),
                    closure=tuple(closure),
                    outcome="accepted" if is_ppc else "rejected",
                    reason=reason,
                )

            if is_ppc:
                yield ConceptEvent(tuple(new_extent), tuple(closure), depth)
                yield from self._events(new_extent, closure, i + 1, depth + 1, detail)

    def events(self, detail: bool = False) -> Iterator[AlgoEvent]:
        extent = list(self.context.objects)
        intent = self._closure_of(extent)
        yield ConceptEvent(tuple(extent), tuple(intent))
        yield from self._events(extent, intent, 0, 1, detail)

    def run(self) -> Iterator[FormalConcept]:
        yield from self._concepts_from_events()
