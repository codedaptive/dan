import os
import tomllib
from collections.abc import Callable

from dan.integration.crate_folders import crate_folders


def _owned_zones(changed: list[str], owners: Callable[[str], set[str]]) -> set[str] | None:
    zones = [owners(folder) for folder in changed]
    return set().union(*zones) if all(zones) else None


def _missing_side(tree, path: str, base: str, cause: str,
                  owners: Callable[[str], set[str]], ports) -> tuple[set[str] | None, str | None]:
    where = os.path.dirname(path)
    if os.path.basename(path) != "Cargo.toml" or not where:
        return None, cause
    side = "HEAD" if cause == "missing-at-base" else base
    existing = ports.proc.run(["git", "show", f"{side}:{path}"], cwd=str(tree), stdin=None)
    if existing.returncode:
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
    if path.endswith(docs) or os.path.basename(path) not in ("Cargo.lock", "Cargo.toml"):
        return set(), None
    changed, reason = crate_folders(tree, path, base, ports=ports)
    if reason in ("missing-at-base", "missing-at-head"):
        return _missing_side(tree, path, base, reason, owners, ports)
    if changed is None:
        return None, reason
    zones = _owned_zones(changed, owners)
    if zones is None:
        return None, reason or "unowned-folder"
    return zones, reason
