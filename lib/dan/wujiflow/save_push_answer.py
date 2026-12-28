from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_remote_name import checkpoint_remote_name
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.manifest.runtime import runtime_settings
from dan.manifest.url_state import url_state
from dan.model.errors import GitError

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_answer(git: GitRemotes, repo: str, manifest: dict) -> tuple[str | None, bool, str]:
    v2 = manifest.get("v2", {})
    ttl = manifest.get("session_cache_ttl", "1h")
    remote, cause = checkpoint_remote_reason(manifest)
    first = runtime_settings(v2, ttl, checkpoint_remote=remote, checkpoint_cause=cause)
    name = checkpoint_remote_name(manifest)
    if not v2.get("save_push", False) or name is None:
        return None, False, first["save_push_reason"]
    try:
        url = git.config(repo, f"remote.{name}.url")
    except GitError as err:
        return None, False, f"unreadable remote {name}: {err}"
    if url is not None:
        return (url, *url_state(name, url))
    if remote is None:
        return None, False, first["save_push_reason"]
    settings = runtime_settings(v2, ttl, checkpoint_remote=remote, checkpoint_url=None, checkpoint_cause=cause)
    return None, settings["save_push"], settings["save_push_reason"]
