from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def session_env(t) -> dict[str, str]:
    """The environment a session exports: SESSION_ENV_DEFAULTS overridden by the manifest's [env], values
    unexpanded (the caller expands)."""
    return {**host.SESSION_ENV_DEFAULTS, **t.env}
