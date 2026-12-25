from collections.abc import Iterator
from pathlib import Path

from dan.landing.shared.group_of_path import group_of_path
from dan.paths.moves import folder_kind
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.zone.plan import TEST_ONE_SKIP_DIRS
from dan.zone.storage import is_file, walk


def _test_files(ports: LandingPorts, tree: str | Path, root: str) -> Iterator[str]:
    for here, folders, names in walk(Path(tree) / root.strip("/"), ports=ports):
        folders[:] = [name for name in folders if not name.startswith(".") and name not in TEST_ONE_SKIP_DIRS]
        folder = Path(here).relative_to(tree)
        for name in names:
            rel = (folder / name).as_posix()
            if is_test_file(rel, include_folders=False) or (name.endswith(".sh") and "tests" in folder.parts):
                yield rel


def roots_of_group(ports: LandingPorts, tree: str | Path, roots: list[str], group: str) -> list[str]:
    def selects(root: str) -> bool:
        package = Path(tree) / root.strip("/")
        if any(is_file(package / manifest, ports=ports) for manifest in ("Cargo.toml", "Package.swift")):
            return folder_kind(f"{root.strip('/')}/x") in (None, group)
        return any(group_of_path(rel) == group for rel in _test_files(ports, tree, root))

    return [root for root in roots if selects(root)]
