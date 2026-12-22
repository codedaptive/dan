from dataclasses import replace
from pathlib import Path

from dan.zone.is_rust_target_dir import is_rust_target_dir
from dan.zone.is_own_test_one import is_own_test_one
from dan.zone.ports import Ports
from dan.zone.refused_text import refused_text
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir, is_file


def _path_group(root: Path, path: Path, ports) -> tuple[str | None, Path | None]:
    if not path.is_relative_to(root) or path == root:
        return None, None
    rel = path.relative_to(root)
    if path.suffix == ".py" and is_file(path, ports=ports):
        kind = ports.rules.folder_kind(str(rel))
        return (kind if kind in ("integration", "validation") else None), None
    if rel == Path("tests/validation") and is_dir(path, ports=ports):
        return "validation", None
    return _rust_group(root, path, ports)


def _rust_group(root: Path, path: Path, ports) -> tuple[str | None, Path | None]:
    if is_rust_target_dir(root, path, ports=ports):
        return "integration", None
    if (path.name == "tests" and is_dir(path, ports=ports) and ports.files.exists(path.parent / "Cargo.toml")
            and is_own_test_one(ports, root)):
        return "integration", None
    if path.suffix == ".rs" and is_file(path, ports=ports):
        for parent in path.parents:
            if is_rust_target_dir(root, parent, ports=ports):
                return "integration", parent.relative_to(root)
    return None, None


def run_dir_group(root: Path, target: str | None, key: str = "", *, ports: Ports) -> tuple[Ports, str, str | None]:
    if not target:
        return ports, key, None
    group, rust_target = _path_group(ports.files.resolve(root), ports.files.resolve(root / ports.expand(target)), ports)
    if not group:
        return ports, key, None
    requested = test_group(ports.env)
    if requested == group:
        return ports, key, None
    if rust_target and requested == "unit":
        return ports, key, refused_text(
            f"{target} is a file of the Rust integration target {rust_target}, so it runs no test of its own. "
            f"Run make zone-test-one DIR={rust_target}.")
    if any(ports.env.get(name, "").strip() for name in ("CODETEAM_TEST_GROUP", "GROUP")):
        return ports, key, refused_text(
            f"{target} belongs to {group} by its path, and this run is {requested}. "
            f"Run it with GROUP unset or GROUP={group}.")
    word = f"test-group={group}"
    if word not in key.split():
        key = f"{key} {word}".strip()
    return replace(ports, env={**ports.env, "CODETEAM_TEST_GROUP": group, "GROUP": group}), key, None
