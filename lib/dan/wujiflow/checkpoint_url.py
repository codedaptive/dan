from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_url_key import checkpoint_url_key

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def checkpoint_url(git: GitRemotes, repo: str, manifest: dict) -> str | None:
    key = checkpoint_url_key(manifest)
    return None if key is None else git.config(repo, key)
