"""NextClosure (Ganter): enumerate closed attribute sets in lectic order."""

from collections.abc import Iterator

from algorithms.base import BaseAlgorithm, FormalConcept
from tracing.events import AlgoEvent, CandidateEvent, ConceptEvent


class NextClosure(BaseAlgorithm):
    """Closed sets in lectic order.

    From the current closed set, attributes are tried from the largest index
    downwards. For attribute `m` the candidate is (current set restricted to
    indices below `m`) + `m`. The candidate is accepted when closing it adds no
    attribute smaller than `m`; that makes it the lectically next closed set.

    `events()` is the implementation and `run()` wraps it, so the step-by-step
    trace and the plain concept stream can never drift apart.
    """

    def events(self, detail: bool = False) -> Iterator[AlgoEvent]:
        extent, intent = self.closure_with_extent([])
        yield ConceptEvent(tuple(extent), tuple(intent))

        all_attributes = self.context.attributes

        while intent != all_attributes:
            accepted: tuple[list[int], list[int]] | None = None

            for m in reversed(all_attributes):
                if m in intent:
                    continue

                self.cost.candidates += 1
                self.cost.list_ops += len(intent)
                prefix = [i for i in intent if i < m]
                candidate = sorted(prefix + [m])
                candidate_extent, closure = self.closure_with_extent(candidate)

                self.cost.list_ops += len(closure)
                new_prefix = [i for i in closure if i < m]
                is_canonical = prefix == new_prefix
                if not is_canonical:
                    self.cost.rejected += 1

                if detail:
                    label = self.attribute_label(m)
                    if is_canonical:
                        reason = (
                            f"Closing {self.format_attributes(candidate)} adds nothing "
                            f"before {label}, so {self.format_attributes(closure)} is the "
                            f"next closed set in lectic order."
                        )
                    else:
                        added = sorted(set(new_prefix) - set(prefix))
                        reason = (
                            f"Closing {self.format_attributes(candidate)} pulls in "
                            f"{self.format_attributes(added)}, which "
                            f"{'comes' if len(added) == 1 else 'come'} before {label} in the "
                            f"attribute order. That closed set is earlier in lectic order and "
                            f"has already been visited, so the candidate is not canonical."
                        )
                    yield CandidateEvent(
                        depth=0,
                        attribute=m,
                        candidate_intent=tuple(candidate),
                        candidate_extent=tuple(candidate_extent),
                        closure=tuple(closure),
                        outcome="accepted" if is_canonical else "rejected",
                        reason=reason,
                    )

                if is_canonical:
                    accepted = (candidate_extent, closure)
                    break

            if accepted is None:
                break

            extent, intent = accepted
            yield ConceptEvent(tuple(extent), tuple(intent))

    def run(self) -> Iterator[FormalConcept]:
        yield from self._concepts_from_events()
