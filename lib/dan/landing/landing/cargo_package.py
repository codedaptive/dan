from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.zone.storage import is_file, matches


def cargo_package(tree: Path, root: str, *, ports: LandingPorts) -> str | None:
    folder = Path(root)
    if any(is_file(tree / folder / manifest, ports=ports) for manifest in ("Cargo.toml", "Package.swift")):
        return None
    package = next((above for above in folder.parents if is_file(tree / above / "Cargo.toml", ports=ports)), None)
    if package is None or folder.relative_to(package).parts[0] != "tests":
        return None
    has_rust = any(matches(tree / folder, "**/*.rs", ports=ports))
    return package.as_posix() if has_rust else None
