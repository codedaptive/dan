from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def session_path_head(t) -> list[str]:
    """The folders a session's PATH starts with: codeteam's bin, for every team."""
    return [f"{host.TOOL_DIR}/bin"]
