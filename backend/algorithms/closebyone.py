"""Close-by-One (Kuznetsov): depth-first closure with a canonicity test."""

from collections.abc import Iterator

from tracing.events import AlgoEvent, CandidateEvent, ConceptEvent

from algorithms.base import BaseAlgorithm, FormalConcept, intersection


class CloseByOne(BaseAlgorithm):
    """Depth-first enumeration from the closure of the empty set.

    At each node the attributes after the branching index are added one at a
    time and closed. A closure is canonical, and therefore a concept discovered
    here for the first time, only when it agrees with the current intent on every
    attribute below the added one; otherwise another branch reaches it first.

    `events()` is the implementation and `run()` wraps it.
    """

    def _events(
        self, intent: list[int], start: int, depth: int, detail: bool
    ) -> Iterator[AlgoEvent]:
        for i in range(start, len(self.context.attributes)):
            if i in intent:
                continue

            candidate = intent + [i]
            candidate_extent, closure = self.closure_with_extent(candidate)

            below_i = list(range(i))
            is_canonical = intersection(intent, below_i) == intersection(closure, below_i)

            if detail:
                label = self.attribute_label(i)
                if is_canonical:
                    reason = (
                        f"Closing {self.format_attributes(candidate)} gives "
                        f"{self.format_attributes(closure)}, which adds nothing before "
                        f"{label}. The candidate is canonical, so this concept is "
                        f"discovered here."
                    )
                else:
                    added = sorted(set(intersection(closure, below_i)) - set(intent))
                    reason = (
                        f"Closing {self.format_attributes(candidate)} pulls in "
                        f"{self.format_attributes(added)}, from before {label}. An earlier "
                        f"branch reaches this concept first, so the candidate is not "
                        f"canonical and is skipped."
                    )
                yield CandidateEvent(
                    depth=depth,
                    attribute=i,
                    candidate_intent=tuple(sorted(candidate)),
                    candidate_extent=tuple(candidate_extent),
                    closure=tuple(closure),
                    outcome="accepted" if is_canonical else "rejected",
                    reason=reason,
                )

            if is_canonical:
                yield ConceptEvent(tuple(candidate_extent), tuple(closure), depth)
                yield from self._events(closure, i + 1, depth + 1, detail)

    def events(self, detail: bool = False) -> Iterator[AlgoEvent]:
        extent, intent = self.closure_with_extent([])
        yield ConceptEvent(tuple(extent), tuple(intent))
        yield from self._events(intent, 0, 1, detail)

    def run(self) -> Iterator[FormalConcept]:
        yield from self._concepts_from_events()
