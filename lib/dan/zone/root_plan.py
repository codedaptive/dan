"""The legs, pytest words, whole-root answer and pytest files of one test root."""
from collections.abc import Callable
from pathlib import Path

from dan.paths.skip_dirs import TEST_ONE_SKIP_DIRS
from dan.zone.is_selected_kind import is_selected_kind
from dan.zone.plan_legs import plan_legs
from dan.zone.pytest_walk import pytest_walk
from dan.zone.real_rel import real_rel
from dan.zone.storage import is_file


def _selects(walked: list[tuple[str, list[str]]], rel: str, group: str, kinds: bool, words: list[str],
             folder_kind: Callable[[str], str | None]) -> bool:
    ignored = [Path(word.removeprefix("--ignore=")) for word in words]
    for sub, names in walked:
        folder = Path(rel) / sub
        if not names or any(folder.is_relative_to(path) for path in ignored):
            continue
        if is_selected_kind(folder_kind((folder / names[0]).as_posix()), group, kinds):
            return True
    return False


def root_plan(path: Path, rel: str, group: str, kinds: bool, *, ports) \
        -> tuple[list[tuple], list[str], bool, list[str]]:
    path, rel = real_rel(path, rel, ports=ports)
    walked = list(pytest_walk(path, skip_dirs=TEST_ONE_SKIP_DIRS, ports=ports))
    pytest_files = sorted((Path(sub) / name).as_posix() for sub, names in walked for name in names)
    if any(is_file(path / manifest, ports=ports) for manifest in ("Cargo.toml", "Package.swift")):
        return [], [], ports.rules.folder_kind(f"{rel}/x") in (None, group), pytest_files
    legs, _, words = plan_legs(path, rel, False, group, kinds, ports=ports)
    whole = any(leg[0] in ("sh", "script", "cargo") for leg in legs) or _selects(
        walked, rel, group, kinds, words, ports.rules.folder_kind)
    return legs, words, whole, pytest_files
