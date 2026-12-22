from dataclasses import replace
from pathlib import Path
from typing import Literal

from dan.zone.is_own_test_one import is_own_test_one
from dan.zone.is_rust_target_dir import is_rust_target_dir
from dan.zone.ports import Ports
from dan.zone.refused_text import refused_text
from dan.zone.run_group import test_group
from dan.zone.storage import children, is_dir, is_file


def _path_group(root: Path, path: Path, ports) -> tuple[str | None, Path | None]:
    if not path.is_relative_to(root) or path == root:
        return None, None
    rel = path.relative_to(root)
    if path.suffix == ".py" and is_file(path, ports=ports):
        kind = ports.rules.folder_kind(str(rel))
        return (kind if kind in ("integration", "validation") else None), None
    if rel == Path("tests/validation") and is_dir(path, ports=ports):
        return "validation", None
    group, rust_target = _rust_group(root, path, ports)
    if group or not is_dir(path, ports=ports) or ports.files.exists(path / "Cargo.toml"):
        return group, rust_target
    kind = ports.rules.folder_kind(f"{rel}/x")
    return (kind if kind in ("integration", "validation") else None), None


def _rust_group(root: Path, path: Path, ports) -> tuple[str | None, Path | None]:
    if is_rust_target_dir(root, path, ports=ports):
        return "integration", path
    if (path.name == "tests" and is_dir(path, ports=ports) and ports.files.exists(path.parent / "Cargo.toml")
            and is_own_test_one(ports, root) and any(is_rust_target_dir(root, p, ports=ports)
                                                    for p in children(path, ports=ports))):
        return "integration", None
    if path.suffix == ".rs" and is_file(path, ports=ports):
        for parent in path.parents:
            if is_rust_target_dir(root, parent, ports=ports):
                return "integration", parent
    return None, None


def run_dir_group(root: Path, target: str | None, key: str = "", *, entry: Literal["submit", "test", "test-one"],
                  ports: Ports) -> tuple[Ports, str, str | None]:
    if not target:
        return ports, key, None
    root = ports.files.resolve(root)
    path = ports.files.resolve(root / ports.expand(target))
    group, rust_target = _path_group(root, path, ports)
    if not group:
        return ports, key, None
    requested = test_group(ports.env)
    explicit = any(ports.env.get(name, "").strip() for name in ("CODETEAM_TEST_GROUP", "GROUP"))
    grouped = replace(ports, env={**ports.env, "CODETEAM_TEST_GROUP": group, "GROUP": group})
    if rust_target and rust_target != path and requested == "unit":
        rel = rust_target.relative_to(root)
        return grouped if entry == "test" and not explicit else ports, key, refused_text(
            f"{target} is a file of the Rust integration target {rel}, so it runs no test of its own. "
            f"Run make zone-test-one DIR={rel}.")
    if explicit and requested != group:
        return ports, key, refused_text(
            f"{target} belongs to {group} by its path, and this run is {requested}. "
            f"Run it with CODETEAM_TEST_GROUP and GROUP unset, or set both to {group}.")
    if rust_target and entry == "test-one":
        return grouped, key, refused_text(
            f"zone-tool test-one runs Rust tests only in the unit group, so it has no run for {target}.")
    word = f"test-group={group}"
    if not explicit and word not in key.split():
        key = f"{key} {word}".strip()
    return grouped, key, None
