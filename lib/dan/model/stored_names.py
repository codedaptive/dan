from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StoredNames:
    made_by: str
    author: str
    sender: str
    session: str
    test_guards: str
    check_output: str
    warm_zone_lock: str
    warm_lock: str
    widen: str
    provenance: str
    effort_cache: str
    zone_guard_actor: str
    email: str
    prepared: str
    adopt: str
    hook_config_prefix: str
    check_ref_prefix: str
