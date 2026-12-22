from pathlib import Path

from dan.zone.package_of import package_of
from dan.zone.plan import plan_tests


def cargo_unit_pointer(root: Path, crate: Path, *, ports) -> str | None:
    resolved_root = ports.files.resolve(root)
    rel = crate.relative_to(resolved_root).as_posix()
    runs, _ = plan_tests(root / rel, rel, False, "unit", False, rust_root=root, ports=ports)
    crates: dict[str, None] = {}
    for kind, file_rel in runs:
        if kind != "cargo":
            continue
        package = package_of(root, Path(file_rel).parent.as_posix(), ports=ports)
        if package is not None:
            crates[package.relative_to(resolved_root).as_posix()] = None
    if not crates:
        return None
    return "Run: " + "; ".join(f"make zone-test-one DIR={c} GROUP=unit" for c in crates)
