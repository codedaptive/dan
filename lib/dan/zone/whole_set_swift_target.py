from pathlib import Path

from dan.zone.package_of import package_of
from dan.zone.read_changed_paths import read_changed_paths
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


def whole_set_swift_target(root: Path, target: str, *, ports) -> tuple[str, str, str] | None:
    try:
        if not whole_set_in_request(root, ports=ports):
            return None
        resolved = ports.files.resolve(root)
        expanded = ports.expand(target)
        path = ports.files.resolve(root / expanded)
        if resolved not in path.parents or not is_dir(path, ports=ports):
            return None
        package = package_of(root, expanded, ports=ports) or resolved
        found = _declared(package, path, ports=ports)
    except (OSError, ValueError):
        return None
    if found is None:
        return None
    relative = path.relative_to(resolved).as_posix()
    changed = read_changed_paths(root, ports=ports)
    if changed and any(in_folder(item, relative) for item in changed):
        return package.relative_to(resolved).as_posix(), *found
    return None
