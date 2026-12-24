import os
from collections.abc import Iterable
from pathlib import Path

from dan.zone.cargo_target_filter import cargo_target_filter
from dan.zone.is_own_test_one import is_own_test_one


def _under(p: str, d: str) -> bool:
    """Whether path p (lane_rel_path's spelling) is strictly under DIR d; for d ".", any path inside the root but it."""
    if os.path.isabs(p) or p == ".." or p.startswith("../"):
        return False
    return p != d and (d == "." or p.startswith(d + "/"))


def cargo_runnable_paths(root: Path, d: str, paths: Iterable[str], *, ports) -> tuple[set[str], dict[str, tuple[str, str]]]:
    named = {p for p in paths if _under(p, d) and ports.files.exists(root / p)}
    nested = {p: pair for p in named if (pair := cargo_target_filter(p))}
    if nested and not is_own_test_one(ports, root):
        return named - nested.keys(), {}
    return named, nested
