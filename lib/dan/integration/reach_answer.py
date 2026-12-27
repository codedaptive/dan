import os
import tomllib
from collections.abc import Callable

from dan.integration.crate_folders import crate_folders
from dan.integration.git_blob_at import git_blob_at
from dan.integration.unowned_cause import unowned_cause


def _missing_side(tree, path: str, base: str, cause: str,
                  owners: Callable[[str], set[str]], ports) -> tuple[set[str] | None, str | None]:
    where = os.path.dirname(path)
    if os.path.basename(path) != "Cargo.toml" or not where:
        return None, cause
    revision, side = ("HEAD", "head") if cause == "missing-at-base" else (base, "base")
    existing, fault = git_blob_at(tree, revision, path, ports)
    if existing is None:
        return None, f"unreadable-at-{side}" if fault == "unreadable" else cause
    try:
        manifest = tomllib.loads(existing)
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
    owned = [owners(folder) for folder in changed]
    cause = reason if all(owned) else unowned_cause(reason)
    zones = set().union(*owned)
    if cause and not zones:
        return None, cause
    return zones, cause
