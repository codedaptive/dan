from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def session_env(t) -> dict[str, str]:
    """The environment a session exports: SESSION_ENV_DEFAULTS overridden by the manifest's [env], values
    unexpanded (the caller expands). Under v5.5 JJ_CONFIG is dropped: on jj history the wrapper sets it and
    no session does; a ccwuji team (`[land] history = "ccwuji"`) has no wrapper (R-28 item 4)."""
    env = {**host.SESSION_ENV_DEFAULTS, **t.env}
    if host.land_v55(t):
        env.pop("JJ_CONFIG", None)
    return env
