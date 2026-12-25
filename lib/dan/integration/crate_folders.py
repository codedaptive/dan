import posixpath
import tomllib
from functools import partial
from pathlib import Path

from dan.integration.unowned_cause import unowned_cause
from dan.testsel.cargo import lock_changed_folders
from dan.testsel.cargo_manifest import manifest_changes
from dan.zone.storage import is_file
from dan.zone.workspace import cargo_package_folders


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


def _reached_folders(root: Path, folders: dict[str, str | tuple[str, ...]],
                     deps: set[str], fields: set[str], ports) -> list[str]:
    return [folder for value in folders.values()
            for folder in ((value,) if isinstance(value, str) else value)
            if _member_reached(ports.files.read_text(root / folder / "Cargo.toml"), deps, fields)]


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
    return _reached_folders(root, folders, deps, fields, ports), cause


def _lock_folders(root: Path, before: str, after: str, ports) -> tuple[list[str] | None, str | None]:
    folders = _packages(root, ports)
    if folders is None:
        return None, "no-workspace-manifest"
    changed = lock_changed_folders(before, after, folders)
    return changed, "unreadable-lock" if changed is None else None


def crate_folders(tree, path: str, base: str | None, *, ports) -> tuple[list[str] | None, str | None]:
    if base is None:
        return None, "no-base"
    before = ports.proc.run(["git", "show", f"{base}:{path}"], cwd=str(tree), stdin=None)
    after = ports.proc.run(["git", "show", f"HEAD:{path}"], cwd=str(tree), stdin=None)
    if before.returncode:
        return None, "missing-at-base"
    if after.returncode:
        return None, "missing-at-head"
    where = posixpath.dirname(path)
    root = Path(tree) / where
    if posixpath.basename(path) == "Cargo.toml":
        changed, cause = _manifest_folders(root, before.text(), after.text(), ports)
    else:
        changed, cause = _lock_folders(root, before.text(), after.text(), ports)
    if changed is None:
        return None, cause
    placed = [posixpath.normpath(posixpath.join(where, folder)) for folder in changed]
    if "." in placed:
        placed.remove(".")
        cause = unowned_cause(cause)
    return placed, cause
