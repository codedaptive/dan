from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def typed_off(t, n):
    """Orc and the designer are the user's own sessions: nothing types into them."""
    return n == "orc" or t.assistants.get(n, {}).get("role") == "designer"
