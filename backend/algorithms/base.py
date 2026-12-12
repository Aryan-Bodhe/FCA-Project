from collections.abc import Iterator

from algorithms.cost import Cost
from models import FormalConcept, FormalContext
from tracing.events import AlgoEvent, ConceptEvent


def intersection(a: list, b: list):
    return [x for x in a if x in set(b)]

def is_subset(a: list, b: list):
    return set(a) <= set(b)

class BaseAlgorithm:
    def __init__(self, context: FormalContext):
        self.concepts: list[FormalConcept] = []
        self.context: FormalContext = context
        #: Work done so far. Filled in as `events()` runs, so it is only
        #: complete once the generator is exhausted. See `algorithms/cost.py`.
        self.cost = Cost()


    def _step(self):
        pass


    def run(self):
        pass


    def _intersect(self, a: list[int], b: list[int]) -> list[int]:
        """`intersection`, with its cost recorded. Use this inside algorithms."""
        self.cost.list_ops += len(a) + len(b)
        return intersection(a, b)

    def _is_subset(self, a: list[int], b: list[int]) -> bool:
        """`is_subset`, with its cost recorded."""
        self.cost.list_ops += len(a) + len(b)
        return is_subset(a, b)

    def derive_objects(self, m: int) -> list[int]:
        if self.context is None:
            raise ValueError("Context not initialised. Call prepare() before any other function.")
        
        self.cost.cells += len(self.context.objects)
        result = []
        for g in self.context.objects:
            if self.context.relations[g][m]:
                result.append(g)
        return result
    
    
    def derive_attributes(self, g: int) -> list[int]:
        if self.context is None:
            raise ValueError("Context not initialised. Call prepare() before any other function.")
        
        self.cost.cells += len(self.context.attributes)
        result = []
        for m in self.context.attributes:
            if self.context.relations[g][m]:
                result.append(m)
        return result


    def closure_of_attributes(self, attributes: list[int]) -> list[int]:
        """
            Computes and returns closure of attribute list.
        """
        if self.context is None:
            raise ValueError("Context not initialised. Call prepare() before any other function.")

        self.cost.closures += 1
        objs = self.context.objects
        for attr in attributes:
            objs = self._intersect(objs, self.derive_objects(attr))

        attrs = self.context.attributes
        for obj in objs:
            attrs = self._intersect(attrs, self.derive_attributes(obj))

        return attrs

    def compute_extent(self, attrs: list[int]):
        """
        Computes the extent set for the given attribute set.
        """
        objs = self.context.objects
        for attr in attrs:
            objs = self._intersect(objs, self.derive_objects(attr))
        return objs

    def compute_intent(self, objs: list[int]):
        """
        Computes the intent set for the given object set.
        """
        attrs = self.context.attributes
        for obj in objs:
            attrs = self._intersect(attrs, self.derive_attributes(obj))
        return attrs


    def remap_concept(self, attrs: list) -> FormalConcept:
        """
            Returns list of (object, attribute) concept pairs from given attribute list.
        """
        if self.context is None:
            raise ValueError("Context not initialised. Call prepare() before any other function.")

        # 1. Find the extent (G) by deriving objects from the intent (M)
        objs = self.compute_extent(attrs)
        
        # 2. Map object indices back to string names
        remapped_objects = self.context.remap_objects(objs)
        
        # 3. Map attribute indices back to string names
        remapped_attributes = self.context.remap_attributes(attrs)
            
        # Return the formal concept as a (G, M) tuple
        return FormalConcept(remapped_objects, remapped_attributes) 


    def closure_with_extent(self, attributes: list[int]) -> tuple[list[int], list[int]]:
        """Closure of an attribute set, together with the extent it derives from.

        Same computation as `closure_of_attributes`, but it also returns the
        intermediate object set instead of discarding it. A set of attributes and
        its closure derive the same objects, so the returned extent is exactly the
        extent of the returned closure. `events()` uses this so that a trace gets
        each concept's extent without a second derivation pass.
        """
        if self.context is None:
            raise ValueError("Context not initialised.")

        self.cost.closures += 1
        objs = list(self.context.objects)
        for attr in attributes:
            objs = self._intersect(objs, self.derive_objects(attr))

        attrs = list(self.context.attributes)
        for obj in objs:
            attrs = self._intersect(attrs, self.derive_attributes(obj))

        return objs, attrs


    def events(self, detail: bool = False) -> Iterator[AlgoEvent]:
        """Stream the algorithm's decisions as `tracing.events` objects.

        Yields a `ConceptEvent` per discovered concept; with `detail=True` also a
        `CandidateEvent` for every attribute the algorithm tests. Everything is in
        integer indices, not remapped labels. Subclasses implement this, and their
        `run()` is a thin label-remapping wrapper over `events(detail=False)`.
        """
        raise NotImplementedError(f"{type(self).__name__} does not implement events()")


    def _concepts_from_events(self) -> Iterator[FormalConcept]:
        """`events(detail=False)` mapped back to labelled `FormalConcept`s."""
        for event in self.events(detail=False):
            if isinstance(event, ConceptEvent):
                yield FormalConcept(
                    self.context.remap_objects(list(event.extent)),
                    self.context.remap_attributes(list(event.intent)),
                )


    # -------------------------------------------------- human-readable helpers
    #
    # All computation above stays on integer indices (AGENTS.md invariant 1).
    # These two are used only to build the explanation text carried by
    # `CandidateEvent.reason`, which a student reads in the UI -- an index like
    # `{3, 8}` means nothing there, `{Asia_Pacific, USA}` does.

    LABEL_LIMIT = 8

    @staticmethod
    def _format_labels(labels: list) -> str:
        shown = [str(label) for label in labels[: BaseAlgorithm.LABEL_LIMIT]]
        hidden = len(labels) - len(shown)
        if hidden > 0:
            shown.append(f"... (+{hidden} more)")
        return "{" + ", ".join(shown) + "}"

    def format_objects(self, objects: list[int]) -> str:
        """`{Air_Canada, Austrian_Airlines}` for a set of object indices."""
        return self._format_labels(self.context.remap_objects(sorted(objects)))

    def format_attributes(self, attributes: list[int]) -> str:
        """`{Europe, USA}` for a set of attribute indices."""
        return self._format_labels(self.context.remap_attributes(sorted(attributes)))

    def attribute_label(self, attribute: int) -> str:
        """Original label of a single attribute index."""
        return str(self.context.attribute_map[attribute])

    def object_label(self, obj: int) -> str:
        """Original label of a single object index."""
        return str(self.context.object_map[obj])
