from collections.abc import Iterable
from pathlib import Path


def codex_project_dirs(launch_dirs: Iterable[str | Path], seat_dirs: Iterable[str | Path]) -> frozenset[str]:
    return frozenset(map(str, (*launch_dirs, *seat_dirs)))
