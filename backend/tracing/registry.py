"""The algorithms the visualiser offers (PLAN.md B5).

One place that maps an API id to a class and to the text a student reads in the
algorithm dropdown. Descriptions describe what the code in `algorithms/` really
does, not the textbook ideal.
"""

from __future__ import annotations

from dataclasses import dataclass

from algorithms import LCM, CloseByOne, InClose, NextClosure
from algorithms.base import BaseAlgorithm
from tracing.schema import AlgorithmId


class UnknownAlgorithm(KeyError):
    """No algorithm with that id. The API maps this to HTTP 404."""


@dataclass(frozen=True)
class AlgorithmInfo:
    id: AlgorithmId
    name: str
    algorithm: type[BaseAlgorithm]
    description: str
    supports_detailed: bool = True


ALGORITHMS: dict[str, AlgorithmInfo] = {
    "next_closure": AlgorithmInfo(
        id="next_closure",
        name="NextClosure",
        algorithm=NextClosure,
        description=(
            "Ganter's algorithm. It walks the closed attribute sets in lectic order, "
            "one strictly after another, by trying attributes from the last to the "
            "first and keeping the first candidate whose closure adds nothing earlier. "
            "It needs no memory of what it has already found, and because it always "
            "reaches a concept after all of its superconcepts, the diagram only ever "
            "grows downwards."
        ),
    ),
    "close_by_one": AlgorithmInfo(
        id="close_by_one",
        name="Close-by-One",
        algorithm=CloseByOne,
        description=(
            "Kuznetsov's algorithm. It descends depth-first, adding one attribute at a "
            "time and closing the result. A canonicity test on the attributes below the "
            "one just added decides whether this branch is the first to reach that "
            "concept, which is what stops duplicates. Concepts can arrive out of order, "
            "so a new one sometimes lands between two already on screen."
        ),
    ),
    "in_close": AlgorithmInfo(
        id="in_close",
        name="In-Close",
        algorithm=InClose,
        description=(
            "Andrews' algorithm. It works on extents rather than intents: each candidate "
            "attribute is intersected into the current object set. Attributes that do "
            "not shrink it are absorbed into the intent for free, which is where the "
            "speed comes from. A concept is only emitted after its recursive descent, "
            "because the descent is what completes its intent."
        ),
    ),
    "lcm": AlgorithmInfo(
        id="lcm",
        name="LCM",
        algorithm=LCM,
        description=(
            "Uno, Kiyomi and Arimura's algorithm, which won the 2004 frequent-itemset "
            "competition and is still the reference for speed. Watch it next to "
            "Close-by-One and nothing happens: it tests the same candidates and finds "
            "the same concepts in the same order, because its prefix-preserving "
            "extension test is Close-by-One's canonicity test. What changed is the "
            "price of a step. It never looks outside the current extent, and it reads "
            "a closure off one sweep of those objects instead of deriving each "
            "attribute separately. Compare the two in the cost panel: the search is "
            "the same, the bill is not."
        ),
    ),
}


def get(algorithm_id: str) -> AlgorithmInfo:
    """Look up an algorithm, raising `UnknownAlgorithm` with the valid ids."""
    try:
        return ALGORITHMS[algorithm_id]
    except KeyError:
        raise UnknownAlgorithm(
            f"Unknown algorithm {algorithm_id!r}. Available: {', '.join(ALGORITHMS)}"
        ) from None
