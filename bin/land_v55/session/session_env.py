from __future__ import annotations

from dan.manifest import launch

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def session_env(t) -> dict[str, str]:
    """The environment a session exports: SESSION_ENV_DEFAULTS overridden by the manifest's [env], values
    unexpanded (the caller expands). Under v5.5 JJ_CONFIG is dropped: a manifest's JJ_CONFIG is never handed
    to a session."""
    return launch.session_variables(host.SESSION_ENV_DEFAULTS, t.env, host.land_v55(t))
