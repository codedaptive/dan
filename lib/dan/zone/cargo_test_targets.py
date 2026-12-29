"""The names of a Cargo package's test targets whose source lies under a folder."""
from pathlib import Path

from dan.zone.storage import is_file, matches


def cargo_test_targets(package: Path, folder: Path, *, ports) -> tuple[str, ...]:
    return tuple(sorted({source.stem if source.parent == package / "tests" else source.parent.name
                         for pattern in ("tests/*.rs", "tests/*/main.rs")
                         for source in matches(package, pattern, ports=ports)
                         if source.is_relative_to(folder) and is_file(source, ports=ports)}))
