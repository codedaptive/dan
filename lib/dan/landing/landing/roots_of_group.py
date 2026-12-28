from collections.abc import Iterator
from pathlib import Path

from dan.landing.landing.compiled_package_markers import COMPILED_PACKAGE_MARKERS
from dan.paths.moves import folder_kind
from dan.paths.testfile_rules import is_test_file
from dan.ports.landing import LandingPorts
from dan.zone.plan import TEST_ONE_SKIP_DIRS, plan_tests
from dan.zone.storage import is_file, walk


def _pytest_files(ports: LandingPorts, tree: str | Path, root: str) -> Iterator[str]:
    for here, folders, names in walk(Path(tree) / root, ports=ports):
        folders[:] = [name for name in folders if not name.startswith(".") and name not in TEST_ONE_SKIP_DIRS]
        yield from (
            (Path(here).relative_to(tree) / name).as_posix()
            for name in names
            if name.endswith(".py") and is_test_file(name, include_folders=False)
        )


def _plan_selects(ports: LandingPorts, tree: str | Path, root: str, group: str, kinds: bool) -> bool:
    runs, _ = plan_tests(Path(tree) / root, root, False, group, kinds, ports=ports.zone_ports())
    run_kinds = {kind for kind, _ in runs}
    if run_kinds & {"sh", "script"} or any(kind == "py" and rel != root for kind, rel in runs):
        return True
    return "py" in run_kinds and any(
        (folder_kind(rel) or "unit") == group if kinds else folder_kind(rel) in (None, group)
        for rel in _pytest_files(ports, tree, root)
    )


def roots_of_group(ports: LandingPorts, tree: str | Path, roots: list[str], group: str, kinds: bool) -> list[str]:
    def selects(root: str) -> bool:
        root = root.strip("/")
        if any(is_file(Path(tree) / root / manifest, ports=ports) for manifest in COMPILED_PACKAGE_MARKERS):
            return folder_kind(f"{root}/x") in (None, group)
        return _plan_selects(ports, tree, root, group, kinds)

    return [root for root in roots if selects(root)]
