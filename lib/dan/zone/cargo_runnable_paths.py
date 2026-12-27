import os
from collections.abc import Iterable
from pathlib import Path

from dan.zone.cargo_module_target import cargo_module_target
from dan.zone.cargo_target_filter import cargo_target_filter
from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.is_own_test_one import is_own_test_one


def _under(p: str, d: str) -> bool:
    if os.path.isabs(p) or p == ".." or p.startswith("../"):
        return False
    return p != d and (d == "." or p.startswith(d + "/"))


def cargo_runnable_paths(root: Path, d: str, paths: Iterable[str], *, ports) -> tuple[set[str], dict[str, tuple[str, str]]]:
    named = {p for p in paths if _under(p, d) and ports.files.exists(root / p)}
    nested = {p: pair for p in named if (pair := cargo_target_filter(p))}
    if nested and not is_own_test_one(ports, root):
        return named - nested.keys(), {}
    runnable = {}
    for path, (folder, _) in nested.items():
        crate = (root / folder).parent.parent
        target = cargo_module_target(crate, (root / path).relative_to(crate), cargo_test_targets(crate, ports=ports),
                                     ports=ports)
        if target is None:
            named.remove(path)
        else:
            runnable[path] = folder, target[1]
    return named, runnable
