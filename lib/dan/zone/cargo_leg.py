"""The cargo leg of a folder that holds test targets of the Cargo package above it."""
from pathlib import Path

from dan.zone.cargo_manifest import cargo_manifest
from dan.zone.cargo_test_targets import cargo_test_targets
from dan.zone.is_cargo_package import is_cargo_package
from dan.zone.is_selected_kind import is_selected_kind
from dan.zone.package_of import package_of
from dan.zone.storage import is_dir


def cargo_leg(path: Path, rel: str, group: str, kinds: bool, *, ports) -> tuple[str, str, tuple[str, ...]] | None:
    if not is_dir(path, ports=ports) or not is_selected_kind(ports.rules.folder_kind(f"{rel}/x"), group, kinds):
        return None
    root = Path(*path.parts[:len(path.parts) - len(Path(rel).parts)])
    tree, folder = ports.files.resolve(root), ports.files.resolve(path)
    package = package_of(root, rel, ports=ports, tracked=ports.git, manifests=("Cargo.toml",), at_root=True)
    if (package in (None, folder) or not package.is_relative_to(tree)
            or not is_cargo_package(package, ports=ports)):
        return None
    manifest = cargo_manifest(package, ports=ports)
    if manifest is None:
        return None
    targets = cargo_test_targets(package, folder, manifest, ports=ports)
    return ("cargo", package.relative_to(tree).as_posix(), targets) if targets else None
