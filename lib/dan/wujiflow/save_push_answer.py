from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.manifest.runtime import runtime_settings
from dan.model.errors import GitError
from dan.wujiflow.checkpoint_url import checkpoint_url

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_answer(git: GitRemotes, repo: str, manifest: dict) -> tuple[str | None, bool, str]:
    v2 = manifest.get("v2", {})
    ttl = manifest.get("session_cache_ttl", "1h")
    remote, cause = checkpoint_remote_reason(manifest)
    first = runtime_settings(v2, ttl, checkpoint_remote=remote, checkpoint_cause=cause)
    if not first["save_push"]:
        return None, False, first["save_push_reason"]
    try:
        url = checkpoint_url(git, repo, manifest)
    except GitError as err:
        return None, False, f"unreadable remote {remote}: {err}"
    settings = runtime_settings(v2, ttl, checkpoint_remote=remote, checkpoint_url=url, checkpoint_cause=cause)
    return url, settings["save_push"], settings["save_push_reason"]
