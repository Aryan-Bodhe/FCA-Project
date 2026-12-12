"""In-Close (Andrews): extent-driven enumeration with partial closure."""

from collections.abc import Iterator

from algorithms.base import BaseAlgorithm, FormalConcept
from tracing.events import AlgoEvent, CandidateEvent, ConceptEvent


class InClose(BaseAlgorithm):
    """Intersect extents instead of closing intents.

    Each candidate attribute is intersected into the current extent. An
    attribute that does not shrink the extent is absorbed into the intent (it is
    part of the closure). One that does shrink it starts a new concept, but only
    if no earlier attribute outside the intent also contains the new extent --
    otherwise an earlier branch owns that concept.

    The concept for a branch is emitted *after* its recursive descent, because
    the descent is what completes its intent. Discovery order therefore differs
    from Close-by-One even though the concept set is identical.

    `events()` is the implementation and `run()` wraps it.
    """

    def _events(
        self, extent: list[int], intent: list[int], start: int, depth: int, detail: bool
    ) -> Iterator[AlgoEvent]:
        n = len(self.context.attributes)
        self.cost.deepen(depth)

        for i in range(start, n):
            if i in intent:
                continue

            self.cost.candidates += 1
            new_extent = self._intersect(extent, self.derive_objects(i))

            if new_extent == extent:
                # Shared by every object already in the extent: part of the closure.
                # This mutates the caller's list on purpose -- the parent branch
                # yields its concept only after this descent has completed its intent.
                self.cost.absorbed += 1
                intent.append(i)
                if detail:
                    yield CandidateEvent(
                        depth=depth,
                        attribute=i,
                        candidate_intent=tuple(sorted(intent)),
                        candidate_extent=tuple(new_extent),
                        closure=None,
                        outcome="absorbed",
                        reason=(
                            f"Every object in {self.format_objects(extent)} has "
                            f"{self.attribute_label(i)}, so the extent does not shrink. "
                            f"{self.attribute_label(i)} joins this concept's intent as part "
                            f"of its closure; no new concept is created."
                        ),
                    )
                continue

            blocker = None
            for j in range(i):
                if j not in intent and self._is_subset(new_extent, self.derive_objects(j)):
                    blocker = j
                    break

            if detail:
                label = self.attribute_label(i)
                if blocker is None:
                    reason = (
                        f"{label} shrinks the extent to {self.format_objects(new_extent)}, and "
                        f"no earlier attribute outside the intent holds for all of those "
                        f"objects, so this branch owns the concept. Descending to complete "
                        f"its intent."
                    )
                else:
                    reason = (
                        f"{label} shrinks the extent to {self.format_objects(new_extent)}, but "
                        f"the earlier attribute {self.attribute_label(blocker)} also holds for "
                        f"every one of those objects. An earlier branch reaches this concept, "
                        f"so the candidate is skipped."
                    )
                yield CandidateEvent(
                    depth=depth,
                    attribute=i,
                    candidate_intent=tuple(sorted(intent + [i])),
                    candidate_extent=tuple(new_extent),
                    closure=None,
                    outcome="accepted" if blocker is None else "rejected",
                    reason=reason,
                )

            if blocker is not None:
                self.cost.rejected += 1
                continue

            new_intent = intent + [i]

            if not new_extent:
                # Empty extent: the intent is everything.
                yield ConceptEvent((), tuple(self.context.attributes), depth + 1)
            else:
                yield from self._events(new_extent, new_intent, i + 1, depth + 1, detail)
                # `new_intent` has grown during the descent above; that completed
                # intent is this concept's.
                yield ConceptEvent(tuple(new_extent), tuple(sorted(new_intent)), depth + 1)

    def events(self, detail: bool = False) -> Iterator[AlgoEvent]:
        extent, intent = self.closure_with_extent([])
        yield ConceptEvent(tuple(extent), tuple(intent))
        yield from self._events(list(extent), list(intent), 0, 0, detail)

    def run(self) -> Iterator[FormalConcept]:
        yield from self._concepts_from_events()
