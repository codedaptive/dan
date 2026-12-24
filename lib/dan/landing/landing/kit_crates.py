from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.zone.storage import children, is_file

MANIFESTS = ("Package.swift", "Cargo.toml", "pyproject.toml")


def kit_crates(ports: LandingPorts, tree, root):
    """The child packages of root when root is a package (a Package.swift, Cargo.toml or pyproject.toml): each direct
    child folder holding a git-tracked Package.swift, Cargo.toml or pyproject.toml, once each, in name order. Git is
    asked only when a direct child holds one on disk. Empty for any other root."""
    kit, top = Path(tree) / root, root.strip("/")
    if not any(is_file(kit / m, ports=ports) for m in MANIFESTS):
        return []
    on_disk = [
        c.name
        for c in children(kit, ports=ports)
        if ports.files.is_dir(c) and any(is_file(c / m, ports=ports) for m in MANIFESTS)
    ]
    if not on_disk:
        return []
    prefix = "" if top == "." else f"{top}/"
    tracked = {
        parts[0]
        for f in ports.git_index.files(str(tree), paths=(top,))
        if len(parts := f[len(prefix) :].split("/")) == 2 and parts[1] in MANIFESTS
    }
    return [f"{prefix}{name}" for name in sorted(on_disk) if name in tracked]
