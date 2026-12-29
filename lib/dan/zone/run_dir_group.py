from dataclasses import replace
from pathlib import Path
from typing import Literal

from dan.paths.env_name import env_name
from dan.zone.cargo_folder_targets import cargo_folder_targets
from dan.zone.is_declared_rust_module import is_declared_rust_module
from dan.zone.is_own_test_one import is_own_test_one
from dan.zone.is_rust_target_dir import is_rust_target_dir
from dan.zone.ports import Ports
from dan.zone.refused_text import refused_text
from dan.zone.run_group import test_group
from dan.zone.storage import children, is_dir, is_file


def _folder_group(folder: Path, ports) -> str | None:
    kind = ports.rules.folder_kind(f"{folder}/x")
    return kind if kind in ("integration", "validation") else None


def _path_group(root: Path, path: Path, explicit: bool, ports) -> tuple[str | None, Path | None]:
    if not path.is_relative_to(root) or path == root:
        return None, None
    rel = path.relative_to(root)
    if path.suffix in (".py", ".sh") and is_file(path, ports=ports):
        return _folder_group(rel.parent, ports), None
    group, rust_target = _rust_group(root, path, ports)
    if not group and not explicit and rel.parts[0] == "tests" and is_dir(path, ports=ports):
        return _folder_group(rel, ports), None
    return group, rust_target


def _rust_group(root: Path, path: Path, ports) -> tuple[str | None, Path | None]:
    if is_rust_target_dir(root, path, ports=ports):
        return "integration", path
    if (path.name == "tests" and is_dir(path, ports=ports) and ports.files.exists(path.parent / "Cargo.toml")
            and is_own_test_one(ports, root) and any(is_rust_target_dir(root, p, ports=ports)
                                                    for p in children(path, ports=ports))):
        return "integration", None
    if path.suffix == ".rs" and is_file(path, ports=ports):
        return _rust_file_group(root, path, ports)
    return None, None


def _rust_file_group(root: Path, path: Path, ports: Ports) -> tuple[str | None, Path | None]:
    for parent in path.parents:
        if is_rust_target_dir(root, parent, ports=ports):
            return "integration", parent
    if ports.env.get(env_name("CODETEAM_TEST_ONE_RUST_MODULES")) != "1" or not is_own_test_one(ports, root):
        return None, None
    for parent in path.parents:
        crate = parent.parent.parent
        if (parent.parent.name == "tests" and crate.is_relative_to(root)
                and is_file(crate / "Cargo.toml", ports=ports)
                and is_file(parent.parent / f"{parent.name}.rs", ports=ports)):
            return "integration", parent
    return None, None


def run_dir_group(root: Path, target: str | None, key: str = "", *, entry: Literal["submit", "test", "test-one"],
                  ports: Ports) -> tuple[Ports, str, str | None]:
    if not target:
        return ports, key, None
    root = ports.files.resolve(root)
    path = ports.files.resolve(root / ports.expand(target))
    group_name = env_name("CODETEAM_TEST_GROUP")
    explicit = any(ports.env.get(name, "").strip() for name in (group_name, "GROUP"))
    group, rust_target = _path_group(root, path, explicit, ports)
    if not group:
        return ports, key, None
    requested = test_group(ports.env)
    grouped = replace(ports, env={**ports.env, group_name: group, "GROUP": group})
    if (rust_target and rust_target != path and requested == "unit"
            and (explicit or not is_declared_rust_module(path, rust_target, ports=ports))):
        rel = rust_target.relative_to(root)
        return grouped if entry == "test" and not explicit else ports, key, refused_text(
            f"{target} is a file of the Rust integration target {rel}, so it runs no test of its own. "
            f"Run make zone-test-one DIR={rel}.")
    if explicit and requested != group:
        return ports, key, refused_text(
            f"{target} belongs to {group} by its path, and this run is {requested}. "
            f"Run it with CODETEAM_TEST_GROUP and GROUP unset, or set both to {group}.")
    if rust_target and entry == "test-one" and not cargo_folder_targets(root, rust_target, ports=ports):
        return grouped, key, refused_text(
            f"{target} is in a Rust test folder with no integration target (main.rs, or a [[test]] path in its "
            f"crate's Cargo.toml), so zone-tool test-one has no run for it.")
    word = f"test-group={group}"
    if not explicit and word not in key.split():
        key = f"{key} {word}".strip()
    return grouped, key, None
