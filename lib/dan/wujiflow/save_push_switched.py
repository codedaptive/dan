from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.runtime import runtime_settings
from dan.model.errors import GitError
from dan.wujiflow.checkpoint_url import checkpoint_url

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_switched(git: GitRemotes, repo: str, manifest: dict) -> bool:
    v2 = manifest.get("v2", {})
    ttl = manifest.get("session_cache_ttl", "1h")
    remote = checkpoint_remote(manifest)
    if not runtime_settings(v2, ttl, checkpoint_remote=remote)["save_push"]:
        return False
    try:
        url = checkpoint_url(git, repo, manifest)
    except GitError:
        return False
    return runtime_settings(v2, ttl, checkpoint_remote=remote, checkpoint_url=url)["save_push"]
