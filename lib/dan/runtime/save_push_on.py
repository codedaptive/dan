from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.runtime import runtime_settings
from dan.manifest.unresolved import UNRESOLVED, Unresolved
from dan.model.errors import GitError
from dan.wujiflow.checkpoint_url import checkpoint_url

if TYPE_CHECKING:
    from dan.ports.git import GitRemotes


def save_push_on(git: GitRemotes, t) -> bool:
    m = t.m
    cfg = m.get("v2", {})
    url: str | None | Unresolved = UNRESOLVED
    if isinstance(cfg, dict) and cfg.get("save_push") is True:
        try:
            url = checkpoint_url(git, str(t.repo), m)
        except GitError:
            url = None
    return runtime_settings(cfg, m.get("session_cache_ttl", "1h"), checkpoint_remote=checkpoint_remote(m),
                            checkpoint_url=url)["save_push"]
