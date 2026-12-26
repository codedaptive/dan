from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_remote import checkpoint_remote

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def checkpoint_url(git: GitRemotes, repo: str, manifest: dict) -> str | None:
    name = checkpoint_remote(manifest)
    if name is None or name.startswith((".", "/")) or ":" in name:
        return None
    return git.config(repo, f"remote.{name}.url")
