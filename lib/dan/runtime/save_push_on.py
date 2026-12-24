from __future__ import annotations

from dan.manifest.checkpoint_remote import checkpoint_remote
from dan.manifest.runtime import runtime_settings


def save_push_on(t) -> bool:
    """Whether team t is switched to save-push: shared's RuntimeSettings.save_push for t's manifest."""
    m = t.m
    settings = runtime_settings(m.get("v2", {}), m.get("session_cache_ttl", "1h"), checkpoint_remote=checkpoint_remote(m))
    return settings["save_push"]
