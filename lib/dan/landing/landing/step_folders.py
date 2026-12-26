from pathlib import Path

from dan.landing.shared.group_of_path import group_of_path
from dan.paths.moves import folder_kind
from dan.paths.skip_dirs import TEST_ONE_SKIP_DIRS
from dan.ports.landing import LandingPorts
from dan.zone.pytest_walk import pytest_walk
from dan.zone.storage import is_file


def _holds_group_tests(
    ports: LandingPorts, tree: str | Path, root: str, group: str, kinds: bool, words: list[str]
) -> bool:
    """Whether a pytest file under root, outside every --ignore folder in words, is one the group selects."""
    ignored = [Path(word.removeprefix("--ignore=")) for word in words]
    for sub, names in pytest_walk(Path(tree) / root, skip_dirs=TEST_ONE_SKIP_DIRS, ports=ports.zone_ports()):
        folder = Path(root) / sub
        if not names or any(folder.is_relative_to(other) for other in ignored):
            continue
        rel = (folder / names[0]).as_posix()
        if group_of_path(rel) == group if kinds else folder_kind(rel) in (None, group):
            return True
    return False


def _root_steps(
    ports: LandingPorts, zone_tool, tree: str | Path, root: str, group: str, kinds: bool
) -> tuple[list[str], list[str]]:
    """The root's step paths, and the legs a root taken whole covers."""
    if any(is_file(Path(tree) / root / manifest, ports=ports) for manifest in ("Cargo.toml", "Package.swift")):
        return [root] if folder_kind(f"{root}/x") in (None, group) else [], []
    legs, _, words = zone_tool.plan_legs(Path(tree) / root, root, False, group, kinds)
    if any(kind in ("sh", "script") for kind, _ in legs) or _holds_group_tests(ports, tree, root, group, kinds, words):
        return [root], [rel for _, rel in legs]
    return [rel for _, rel in legs if rel != root], []


def step_folders(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool) -> list[str]:
    """The folders and files to test for the group, each once: real paths in the tree, or as given when outside it."""
    zone_tool = ports.zone_tool()
    real_tree = ports.files.resolve(Path(tree))

    def real(path: str) -> str:
        resolved = ports.files.resolve(Path(tree) / path)
        return resolved.relative_to(real_tree).as_posix() if resolved.is_relative_to(real_tree) else path

    steps, taken = [], set()
    for root in roots:
        found, covered = _root_steps(ports, zone_tool, tree, root.strip("/"), group, kinds)
        steps += [path for path in dict.fromkeys(map(real, found)) if path not in taken]
        taken.update(steps, map(real, covered))
    return steps
