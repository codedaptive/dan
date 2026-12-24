import os
import tomllib
from collections.abc import Callable
from functools import partial
from pathlib import Path

from dan.testsel.cargo import lock_changed_folders
from dan.testsel.cargo_manifest import manifest_changes
from dan.zone.storage import is_file
from dan.zone.workspace import cargo_package_folders


def _owned_zones(where: str, changed: list[str], owners: Callable[[str], set[str]]) -> set[str] | None:
    zones = [owners(f"{where}/{folder}" if where else folder) for folder in changed]
    return set().union(*zones) if all(zones) else None


def _inherits(table: dict, names: set[str]) -> bool:
    return any(isinstance(table.get(key), dict) and table[key].get("workspace") is True for key in names)


def _member_reached(text: str, deps: set[str], fields: set[str]) -> bool:
    try:
        member = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return False
    if _inherits(member.get("package", {}), fields):
        return True
    return any(_inherits(section.get(kind, {}), deps)
               for section in (member, *member.get("target", {}).values())
               for kind in ("dependencies", "dev-dependencies", "build-dependencies"))


def _packages(root: Path, ports) -> dict[str, str | tuple[str, ...]] | None:
    files = ports.files
    return cargo_package_folders(root, walk=files.walk, is_file=partial(is_file, ports=ports), read=files.read_text)


def _manifest_folders(root: Path, old: str, new: str, ports) -> tuple[list[str] | None, str | None]:
    changes = manifest_changes(old, new)
    if changes is None:
        return None, "unreadable-manifest"
    deps, fields, unplaced = changes
    cause = None
    if unplaced:
        cause = f"unplaced-table:{','.join(sorted(unplaced))}"
    if not deps and not fields:
        return (None, cause) if cause else ([], None)
    folders = _packages(root, ports)
    if folders is None:
        return None, cause or "no-workspace-manifest"
    reached = []
    for value in folders.values():
        for folder in (value,) if isinstance(value, str) else value:
            if _member_reached(ports.files.read_text(root / folder / "Cargo.toml"), deps, fields):
                reached.append(folder)
    if "." in reached:
        return None, cause or "unowned-folder"
    return reached, cause


def _lock_folders(root: Path, before, after, ports) -> tuple[list[str] | None, str | None]:
    folders = _packages(root, ports)
    if folders is None:
        return None, "no-workspace-manifest"
    changed = lock_changed_folders(before.text(), after.text(), folders)
    return changed, "unreadable-lock" if changed is None else None


def _missing_side(name: str, where: str, before, after,
                  owners: Callable[[str], set[str]]) -> tuple[set[str] | None, str | None]:
    existing, cause = (after, "missing-at-base") if before.returncode else (before, "missing-at-head")
    if existing.returncode or name != "Cargo.toml" or not where:
        return None, cause
    try:
        manifest = tomllib.loads(existing.text())
    except tomllib.TOMLDecodeError:
        return None, cause
    if isinstance(manifest.get("workspace"), dict) or owners(where):
        return None, cause
    return set(), None


def reach_answer(tree, path: str, base: str | None, docs: tuple[str, ...],
                 owners: Callable[[str], set[str]], *, ports) -> tuple[set[str] | None, str | None]:
    name = os.path.basename(path)
    if path.endswith(docs) or name not in ("Cargo.lock", "Cargo.toml"):
        return set(), None
    if base is None:
        return None, "no-base"
    before = ports.proc.run(["git", "show", f"{base}:{path}"], cwd=str(tree), stdin=None)
    after = ports.proc.run(["git", "show", f"HEAD:{path}"], cwd=str(tree), stdin=None)
    where = os.path.dirname(path)
    if before.returncode or after.returncode:
        return _missing_side(name, where, before, after, owners)
    root = Path(tree) / where
    if name == "Cargo.toml":
        changed, reason = _manifest_folders(root, before.text(), after.text(), ports)
    else:
        changed, reason = _lock_folders(root, before, after, ports)
    if changed is None:
        return None, reason
    zones = _owned_zones(where, changed, owners)
    if zones is None:
        return None, reason or "unowned-folder"
    return zones, reason
