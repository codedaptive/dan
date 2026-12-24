from pathlib import Path

from dan.zone.storage import is_file


def is_own_test_one(ports, root: Path) -> bool:
    return any(is_file(root / name, ports=ports) for name in ("GNUmakefile", "makefile", "Makefile"))
