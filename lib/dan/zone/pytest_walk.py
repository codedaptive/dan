"""The walk over a folder's pytest files."""
from collections.abc import Collection, Iterator
from pathlib import Path

from dan.paths.is_test_name import is_test_name
from dan.zone.storage import walk


def pytest_walk(folder: Path, *, skip_dirs: Collection[str], ports) -> Iterator[tuple[str, list[str]]]:
    for here, dirs, files in walk(folder, ports=ports):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in skip_dirs)
        yield str(Path(here).relative_to(folder)), sorted(f for f in files if is_test_name(f))
