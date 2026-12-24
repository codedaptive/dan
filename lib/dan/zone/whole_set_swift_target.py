from dataclasses import dataclass
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.package_of import package_of
from dan.zone.read_changed_paths import read_changed_paths
from dan.zone.run_group import test_group
from dan.zone.storage import is_dir, is_file
from dan.zone.swift_targets import GROUP_FOLDERS, in_folder, swift_targets
from dan.zone.whole_set_in_request import whole_set_in_request


def _declared(package: Path, path: Path, *, ports) -> tuple[str, str] | None:
    relative = path.relative_to(package).as_posix()
    group = next((g for g, folder in GROUP_FOLDERS.items() if in_folder(relative, folder)), None)
    manifest = package / "Package.swift"
    if group is None or not is_file(manifest, ports=ports):
        return None
    for name, declared in swift_targets(ports.files.read_text(manifest, errors="replace")):
        if not name or not declared:
            continue
        while declared.startswith("./"):
            declared = declared[2:]
        if declared.rstrip("/") == relative:
            return name, group
    return None


@dataclass(frozen=True)
class _SwiftTarget:
    package: str
    names: tuple[str, ...]
    group: str
    package_root: bool


def _package_root(manifest: Path, relative: str, in_request: bool, *, ports) -> _SwiftTarget | None:
    if ports.env.get("SWIFT_TEST_ARGS", "").strip():
        return None
    if in_request and ports.env.get(env_name("CODETEAM_LANDING")) != "1":
        return None
    group = test_group(ports.env)
    if group not in GROUP_FOLDERS:
        return None
    names = tuple(dict.fromkeys(
        name for name, declared in swift_targets(ports.files.read_text(manifest, errors="replace"))
        if name and in_folder(declared, GROUP_FOLDERS[group])
    ))
    return _SwiftTarget(relative, names, group, package_root=True) if names else None


def whole_set_swift_target(root: Path, target: str, *, ports) -> _SwiftTarget | None:
    try:
        resolved = ports.files.resolve(root)
        expanded = ports.expand(target)
        path = ports.files.resolve(root / expanded)
        relative = path.relative_to(resolved).as_posix()
        if not is_dir(path, ports=ports):
            return None
        in_request = whole_set_in_request(root, ports=ports)
        manifest = path / "Package.swift"
        if is_file(manifest, ports=ports):
            return _package_root(manifest, relative, in_request, ports=ports)
        if not in_request or path == resolved:
            return None
        package = package_of(root, expanded, ports=ports) or resolved
        found = _declared(package, path, ports=ports)
    except (OSError, ValueError):
        return None
    if found is None:
        return None
    changed = read_changed_paths(root, ports=ports)
    if changed and any(in_folder(item, relative) for item in changed):
        name, group = found
        return _SwiftTarget(package.relative_to(resolved).as_posix(), (name,), group, package_root=False)
    return None
