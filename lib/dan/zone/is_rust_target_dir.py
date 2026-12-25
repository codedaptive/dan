from pathlib import Path

from dan.zone.is_own_test_one import is_own_test_one
from dan.zone.storage import children, is_dir, is_file


def is_rust_target_dir(root: Path, path: Path, *, ports) -> bool:
    return (path.parent.name == "tests" and path.parent.parent.is_relative_to(root)
            and path != root / "tests/validation" and is_dir(path, ports=ports)
            and ports.files.exists(path.parent.parent / "Cargo.toml") and is_own_test_one(ports, root)
            and any(p.suffix == ".rs" and is_file(p, ports=ports) for p in children(path, ports=ports)))
