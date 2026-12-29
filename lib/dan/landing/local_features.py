"""Land's stand-in for the FeatureGraph port: one JSON file of child records, changed under its lock."""
import json
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Literal

from dan.landing.cleanup_pending import CleanupPending
from dan.landing.feature import Feature
from dan.landing.feature_child import FeatureChild
from dan.landing.feature_error import FeatureError
from dan.landing.feature_graph import FeatureGraph
from dan.landing.shared.records import read_record
from dan.ports.files import Files


class LocalFeatures(FeatureGraph):
    def __init__(self, files: Files, path: Path, lock: Callable[[Path], AbstractContextManager[None]]) -> None:
        self._files = files
        self._path = path
        self._lock = lock

    def cut(self, child: str, parent: str, group: str, dependencies: tuple[str, ...]) -> None:
        with self._change() as records:
            if record := records.get(child):
                if not (record["state"] == "open" and (record["parent"], record["group"]) == (parent, group)
                        and set(dependencies) <= set(record["dependencies"])):
                    raise FeatureError(3, f"{child} is already a {record['state']} child of {record['parent']}")
                return
            for producer in dependencies:
                _require_producer(records, child, parent, producer)
            records[child] = {"parent": parent, "group": group, "state": "open",
                              "dependencies": list(dict.fromkeys(dependencies))}

    def feature(self, parent: str) -> Feature:
        records = self._read()
        children = tuple(_child(records, name) for name, record in sorted(records.items())
                         if record["parent"] == parent)
        if not children:
            raise FeatureError(4, f"no feature {parent}")
        live = [child for child in children if child.state != "withdrawn"]
        ready = bool(live) and all(child.state == "closed" and not child.unmet_dependencies for child in live)
        return Feature(parent, children, ready)

    def add_dependency(self, child: str, producer: str) -> None:
        with self._change() as records:
            record = records.get(child)
            if record is None or record["state"] != "open":
                raise FeatureError(3, f"{child} is not an open child")
            _require_producer(records, child, record["parent"], producer)
            if producer not in record["dependencies"]:
                record["dependencies"].append(producer)

    def close(self, child: str, clean_failed: str | Literal[False] = False) -> None:
        with self._change() as records:
            if record := records.get(child):
                if record["state"] != "withdrawn":
                    record["state"] = "closed"
                if clean_failed is not False:
                    record["cleanup_error"] = clean_failed

    def cleanup_pending(self) -> tuple[CleanupPending, ...]:
        return tuple(CleanupPending(name, record["group"], record["cleanup_error"])
                     for name, record in sorted(self._read().items()) if "cleanup_error" in record)

    def cleanup_resolved(self, child: str) -> None:
        with self._change() as records:
            records.get(child, {}).pop("cleanup_error", None)

    def result(self, child: str, revision: str, revision_of: dict[str, str]) -> None:
        with self._change() as records:
            if record := records.get(child):
                record["result"] = [revision, revision_of]

    def evaluate(self, child: str, revision: str, revision_of: dict[str, str]) -> bool:
        return self._read().get(child, {}).get("result") == [revision, revision_of]

    def _read(self) -> dict:
        with self._faults():
            return read_record(self._files, self._path, {})

    @contextmanager
    def _faults(self) -> Iterator[None]:
        try:
            yield
        except (OSError, ValueError) as error:
            raise FeatureError(5, f"feature store {self._path}: {error}") from error

    @contextmanager
    def _change(self) -> Iterator[dict]:
        with self._faults(), self._lock(self._path.with_suffix(".lock")):
            records = read_record(self._files, self._path, {})
            before = json.dumps(records)
            yield records
            if json.dumps(records) != before:
                self._files.write_atomic(self._path, json.dumps(records, indent=1) + "\n", durable=True)


def _child(records: dict, name: str) -> FeatureChild:
    record = records[name]
    dependencies = tuple(record["dependencies"])
    unmet = tuple(producer for producer in dependencies if records[producer]["state"] != "closed")
    return FeatureChild(name, record["group"], record["state"], dependencies, unmet, "cleanup_error" in record)


def _require_producer(records: dict, child: str, parent: str, producer: str) -> None:
    if records.get(producer, {}).get("parent") != parent:
        raise FeatureError(3, f"unknown sibling {producer} of feature {parent}")
    if chain := _chain(records, producer, child):
        raise FeatureError(3, f"dependency cycle: {' -> '.join([*reversed(chain), child])}")


def _chain(records: dict, start: str, goal: str) -> list[str]:
    """The path from start through its producers to goal, [] when goal is not upstream of start."""
    if start == goal:
        return [start]
    for producer in records[start]["dependencies"]:
        if rest := _chain(records, producer, goal):
            return [start, *rest]
    return []
