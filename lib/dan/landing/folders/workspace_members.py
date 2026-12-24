from __future__ import annotations

import tomllib
from collections.abc import Callable
from pathlib import PurePosixPath


def workspace_members(manifest: bytes, root: PurePosixPath, expand: Callable[[list[str]], list[str]]) -> list[PurePosixPath]:
    """The folders that the [workspace] members of root's Cargo.toml name, without those at or below an exclude
    entry. expand turns repository path patterns into the paths a commit holds. A manifest that is not TOML, or has
    no [workspace] table, names none."""
    try:
        workspace = tomllib.loads(manifest.decode()).get("workspace", {})
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        return []
    excluded = [root / entry for entry in workspace.get("exclude", [])]
    members = map(PurePosixPath, expand([str(root / entry) for entry in workspace.get("members", [])]))
    return [member for member in members if not any(member.is_relative_to(entry) for entry in excluded)]
