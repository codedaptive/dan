"""Whether a folder's Cargo.toml declares a package (is_cargo_package)."""
from pathlib import Path

from dan.zone.cargo_manifest import cargo_manifest


def is_cargo_package(folder: Path, *, ports) -> bool:
    """True when DIR's Cargo.toml has a [package] table. A missing or malformed manifest is False, and so is a
    virtual workspace."""
    return isinstance((cargo_manifest(folder, ports=ports) or {}).get("package"), dict)
