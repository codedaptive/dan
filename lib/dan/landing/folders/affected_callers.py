from __future__ import annotations

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path

from dan.landing.folders.ting_reason_unreadable import ting_reason_unreadable
from dan.landing.shared.commands import git
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def affected_callers(
    ports: LandingPorts, tree: Path, own: list[str], moved: list[str], *, strict: bool = False
) -> list[str]:
    if not own:
        return ["no own diff paths; no ccting affected call"]
    own, moved = sorted(own), sorted(moved)
    tracked = cache(lambda: _tracked_paths(ports, tree))
    return [
        *(_carry_line(ports, tree, file, "own diff to zone move", moved, tracked, strict) for file in own),
        *(_carry_line(ports, tree, file, "zone move to own diff", own, tracked, strict) for file in moved),
    ]


def _carry_line(
    ports: LandingPorts, tree: Path, file: str, direction: str, changed: list[str], tracked: Callable[[], list[str]],
    strict: bool,
) -> str:
    argv = ["affected", "-j", "-d", "5", "-f", file, *changed]
    call = f"{file} ({direction}): {' '.join(['ccting', *argv])}"
    try:
        affected = _affected_tests(ports, tree, argv, {file, *changed}, tracked, strict)
    except (ProcessError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"{call}: unreadable: {error}; run tool-check again") from error
    if file in affected:
        raise RuntimeError(f"{call}: reach; run tool-check again")
    return f"{call}: no reach"


def _affected_tests(
    ports: LandingPorts, tree: Path, argv: list[str], files: set[str], tracked: Callable[[], list[str]],
    strict: bool,
) -> list[str]:
    result = ports.proc.run([ports.ting, *argv], cwd=str(tree))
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
    for reason in _reasons(answer, strict):
        if unreadable := ting_reason_unreadable(reason, files, tracked):
            raise ValueError(unreadable)
    return affected


def _reasons(answer: dict, strict: bool) -> list[dict]:
    completeness = answer.get("completeness", {})
    reasons = completeness.get("reasons", [])
    if strict and (not isinstance(reasons, list) or not reasons and completeness.get("complete") is not True):
        raise ValueError("completeness names no readable reason")
    return reasons


def _tracked_paths(ports: LandingPorts, tree: Path) -> list[str]:
    listed = git(ports, tree, "ls-files", "-z", check=False)
    if listed.returncode:
        raise ValueError(f"git ls-files failed: {listed.stderr.strip()}")
    return [path for path in listed.stdout.split("\0") if path]
