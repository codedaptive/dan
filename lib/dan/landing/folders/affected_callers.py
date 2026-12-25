from __future__ import annotations

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path, PurePosixPath

from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def affected_callers(ports: LandingPorts, tree: Path, own: list[str], moved: list[str]) -> int:
    if not own or not moved:
        return 0
    own, moved = sorted(own), sorted(moved)
    tracked = cache(lambda: _tracked_paths(ports, tree))
    for calls, file in enumerate(own, 1):
        if file in _affected(ports, tree, file, moved, tracked):
            raise RuntimeError(f"the zone move reaches {file} in the own diff (ccting affected, after {calls} calls); "
                               "run tool-check again")
    for calls, file in enumerate(moved, len(own) + 1):
        if file in _affected(ports, tree, file, own, tracked):
            raise RuntimeError(f"the own diff reaches {file}, which the zone move changed (ccting affected, after "
                               f"{calls} calls); run tool-check again")
    return len(own) + len(moved)


def _affected(
    ports: LandingPorts, tree: Path, file: str, changed: list[str], tracked: Callable[[], list[str]]
) -> list[str]:
    try:
        result = ports.proc.run([ports.ting, "affected", "-j", "-d", "5", "-f", file, *changed], cwd=str(tree))
        if result.returncode:
            raise ValueError(f"exit {result.returncode}")
        answer = json.loads(result.text())
        if not isinstance(answer, dict):
            raise ValueError("the answer is not a JSON object")
        affected = answer.get("affectedTests")
        if not isinstance(affected, list) or not all(isinstance(path, str) for path in affected):
            raise ValueError("affectedTests is not a list of paths")
        if stale := answer.get("staleFiles"):
            raise ValueError(f"the index is stale: {stale}")
        for reason in answer.get("completeness", {}).get("reasons", []):
            _require_known(reason, {file, *changed}, tracked)
    except (ProcessError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"ccting affected gave no readable answer for {file}: {error}; "
                           "run tool-check again") from error
    return affected


def _require_known(reason: dict, files: set[str], tracked: Callable[[], list[str]]) -> None:
    if reason["kind"] == "not-indexed":
        if missing := files.intersection(reason["detail"].partition(": ")[2].split(", ")):
            raise ValueError(f"not in the index: {', '.join(sorted(missing))}")
    elif reason["kind"] == "unresolved":
        for name in reason["detail"].partition(" named ")[2].split(", "):
            if ("." in name or "/" in name) and _in_repository(name, tracked()):
                raise ValueError(f"unresolved reference {name} is inside the repository")


def _in_repository(name: str, tracked: list[str]) -> bool:
    module = name.replace(".", "/")
    return any(
        name in (path, PurePosixPath(path).name)
        or f"/{PurePosixPath(path).with_suffix('')}".endswith(f"/{module}")
        for path in tracked
    )


def _tracked_paths(ports: LandingPorts, tree: Path) -> list[str]:
    listed = git(ports, tree, "ls-files", "-z", check=False)
    if listed.returncode:
        raise ValueError(f"git ls-files failed: {listed.stderr.strip()}")
    return [path for path in listed.stdout.split("\0") if path]
