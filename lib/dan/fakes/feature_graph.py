from dataclasses import dataclass

from dan.model.absent_parent import AbsentParent
from dan.model.bad_dependency import BadDependency
from dan.model.feature_child import FeatureChild
from dan.model.feature_cleanup_pending import FeatureCleanupPending
from dan.model.feature_store_fault import FeatureStoreFault
from dan.model.feature_view import FeatureView


@dataclass
class _Child:
    parent: str
    group: str
    dependencies: tuple[str, ...]
    state: str = "open"
    clean_failed: str | None = None
    evidence: tuple[str, ...] = ()


class MemoryFeatureGraph:
    def __init__(self) -> None:
        self._parents: set[str] = set()
        self._children: dict[str, _Child] = {}
        self._partial_reads: set[str] = set()

    def cut(self, id: str, *, parent: str | None = None, group: str | None = None,
            depends_on: tuple[str, ...] = ()) -> None:
        if id in self._parents or id in self._children:
            raise BadDependency(f"record-exists: {id} is already cut")
        if id.casefold() in {known.casefold() for known in (*self._parents, *self._children)}:
            raise BadDependency(f"id-clash: {id} differs only in case from a cut record")
        if parent is None:
            self._parents.add(id)
            return
        if parent not in self._parents:
            raise AbsentParent(parent)
        if group is None:
            raise ValueError(f"child {id} needs a group")
        for producer in depends_on:
            self._require_sibling(id, parent, producer)
        self._children[id] = _Child(parent, group, tuple(dict.fromkeys(depends_on)))

    def add_dependency(self, id: str, *, depends_on: str, at: str, actor: str,
                       evidence: str | None = None) -> None:
        child = self._children.get(id)
        if child is None:
            raise BadDependency(f"{id} takes no new dependency")
        if depends_on in child.dependencies:
            return
        if child.state != "open":
            raise BadDependency(f"transition-not-allowed: {id} takes no new dependency")
        self._require_sibling(id, child.parent, depends_on)
        if path := self._path(depends_on, id, set()):
            raise BadDependency(f"cycle: {' -> '.join((id, *path))}")
        child.dependencies += (depends_on,)

    def feature(self, parent: str) -> FeatureView:
        if parent not in self._parents:
            raise AbsentParent(parent)
        if parent in self._partial_reads:
            raise FeatureStoreFault(f"{parent} was read only in part")
        children = tuple(self._view(id) for id, child in sorted(self._children.items())
                         if child.parent == parent)
        live = [child for child in children if child.state != "withdrawn"]
        ready = bool(live) and all(child.state == "closed" and not child.unmet_dependencies
                                   for child in live)
        return FeatureView(True, parent, children, ready)

    def close(self, id: str, *, clean_failed: str | None = None) -> None:
        child = self._children[id]
        if child.state != "withdrawn":
            child.state = "closed"
        if clean_failed is not None:
            child.clean_failed = clean_failed

    def cleanup_pending(self) -> tuple[FeatureCleanupPending, ...]:
        return tuple(FeatureCleanupPending(id, child.group, child.clean_failed)
                     for id, child in sorted(self._children.items())
                     if child.clean_failed is not None)

    def cleanup_resolved(self, id: str, *, at: str, actor: str, evidence: str | None = None) -> None:
        self._children[id].clean_failed = None

    def seed_withdrawn(self, id: str) -> None:
        self._children[id].state = "withdrawn"

    def seed_evidence(self, id: str, evidence: tuple[str, ...]) -> None:
        self._children[id].evidence = evidence

    def read_evidence(self, id: str) -> tuple[str, ...]:
        return self._children[id].evidence

    def seed_partial_read(self, parent: str) -> None:
        self._partial_reads.add(parent)

    def _require_sibling(self, id: str, parent: str, producer: str) -> None:
        sibling = self._children.get(producer)
        if sibling is None or sibling.parent != parent:
            raise BadDependency(f"{id}: {producer} is not a sibling")

    def _path(self, start: str, target: str, visited: set[str]) -> tuple[str, ...] | None:
        if start == target:
            return (start,)
        visited.add(start)
        for producer in self._children[start].dependencies:
            if producer not in visited and (path := self._path(producer, target, visited)):
                return (start, *path)
        return None

    def _view(self, id: str) -> FeatureChild:
        child = self._children[id]
        unmet = tuple(producer for producer in child.dependencies
                      if self._children[producer].state != "closed")
        return FeatureChild(id, child.group, child.state, child.dependencies, unmet,
                            child.clean_failed is not None)
