from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.zone.is_cargo_package import is_cargo_package
from dan.zone.package_of import package_of
from dan.zone.storage import is_file, matches


def cargo_package(tree: Path, root: str, *, ports: LandingPorts,
                  memo: dict[Path, str | None] | None = None) -> str | None:
    memo = {} if memo is None else memo
    if tree / root not in memo:
        memo[tree / root] = _lookup(tree, root, ports)
    return memo[tree / root]


def _lookup(tree: Path, root: str, ports: LandingPorts) -> str | None:
    if is_file(tree / root / "Package.swift", ports=ports):
        return None
    real_tree, folder = ports.files.resolve(tree), ports.files.resolve(tree / root)
    package = package_of(tree, root, ports=ports, tracked=ports.git_index, manifests=("Cargo.toml",), at_root=True)
    if (package in (None, folder) or not package.is_relative_to(real_tree)
            or folder.relative_to(package).parts[0] != "tests" or not is_cargo_package(package, ports=ports)):
        return None
    return package.relative_to(real_tree).as_posix() if any(matches(folder, "**/*.rs", ports=ports)) else None
