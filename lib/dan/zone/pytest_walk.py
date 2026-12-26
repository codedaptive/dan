"""The walk over a folder's pytest files."""
from collections.abc import Iterator, Set as AbstractSet
from pathlib import Path

from dan.paths.is_test_name import is_test_name
from dan.zone.storage import pruned_walk


def pytest_walk(folder: Path, *, skip_dirs: AbstractSet[str], ports) -> Iterator[tuple[str, list[str]]]:
    for sub, files in pruned_walk(folder, skip_dirs=skip_dirs, ports=ports):
        yield sub, sorted(f for f in files if is_test_name(f))
