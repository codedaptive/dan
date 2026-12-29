"""Land's stand-in for the FeatureGraph port over one FeatureStore."""
from dan.landing.feature_child import FeatureChild
from dan.landing.feature_cleanup_pending import FeatureCleanupPending
from dan.landing.feature_error import AbsentParent, BadDependency
from dan.landing.feature_graph import FeatureGraph
from dan.landing.feature_store import FeatureStore
from dan.landing.feature_view import FeatureView


class LocalFeatures(FeatureGraph):
    def __init__(self, store: FeatureStore) -> None:
        self._store = store

    def cut(self, id: str, *, parent: str | None = None, group: str | None = None,
            depends_on: tuple[str, ...] = ()) -> None:
        if parent is not None and group is None:
            raise ValueError(f"child {id} needs a group")
        with self._store.change(_empty()) as records:
            parents, children = records["parents"], records["children"]
            if id in parents or id in children:
                raise BadDependency(f"{id} is already cut")
            if parent is None:
                parents.append(id)
                return
            if parent not in parents:
                raise AbsentParent(parent)
            for producer in depends_on:
                _require_sibling(children, id, parent, producer)
            children[id] = {"parent": parent, "group": group, "state": "open",
                            "dependencies": list(dict.fromkeys(depends_on))}

    def add_dependency(self, id: str, *, depends_on: str, at: str, actor: str,
                       evidence: str | None = None) -> None:
        with self._store.change(_empty()) as records:
            children = records["children"]
            child = children.get(id)
            if child is None or child["state"] != "open":
                raise BadDependency(f"{id} takes no new dependency")
            _require_sibling(children, id, child["parent"], depends_on)
            if path := _path(children, depends_on, id):
                raise BadDependency(f"cycle: {' -> '.join((id, *path))}")
            if depends_on not in child["dependencies"]:
                child["dependencies"].append(depends_on)

    def feature(self, parent: str) -> FeatureView:
        records = self._store.read(_empty())
        if parent not in records["parents"]:
            raise AbsentParent(parent)
        children = tuple(_view(records["children"], id) for id, child in sorted(records["children"].items())
                         if child["parent"] == parent)
        live = [child for child in children if child.state != "withdrawn"]
        ready = bool(live) and all(child.state == "closed" and not child.unmet_dependencies for child in live)
        return FeatureView(True, parent, children, ready)

    def close(self, id: str, *, clean_failed: str | None = None) -> None:
        with self._store.change(_empty()) as records:
            child = records["children"][id]
            if child["state"] != "withdrawn":
                child["state"] = "closed"
            if clean_failed is not None:
                child["clean_failed"] = clean_failed

    def cleanup_pending(self) -> tuple[FeatureCleanupPending, ...]:
        return tuple(FeatureCleanupPending(id, child["group"], child["clean_failed"])
                     for id, child in sorted(self._store.read(_empty())["children"].items())
                     if "clean_failed" in child)

    def cleanup_resolved(self, id: str, *, at: str, actor: str, evidence: str | None = None) -> None:
        with self._store.change(_empty()) as records:
            records["children"][id].pop("clean_failed", None)


def _empty() -> dict:
    return {"parents": [], "children": {}}


def _view(children: dict, id: str) -> FeatureChild:
    child = children[id]
    dependencies = tuple(child["dependencies"])
    unmet = tuple(producer for producer in dependencies if children[producer]["state"] != "closed")
    return FeatureChild(id, child["group"], child["state"], dependencies, unmet, "clean_failed" in child)


def _require_sibling(children: dict, id: str, parent: str, producer: str) -> None:
    if children.get(producer, {}).get("parent") != parent:
        raise BadDependency(f"{id}: {producer} is not a sibling")


def _path(children: dict, start: str, target: str) -> tuple[str, ...]:
    """The path from start through its producers to target, empty when target is not upstream of start."""
    if start == target:
        return (start,)
    for producer in children[start]["dependencies"]:
        if path := _path(children, producer, target):
            return (start, *path)
    return ()
