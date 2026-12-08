from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def session_path_head(t) -> list[str]:
    """The folders a session's PATH starts with. Under v5.5 on jj history the jj wrapper comes first, so every `jj` a
    session runs goes through it and gets the team's config (SPEC v5.5 §11); a ccwuji team
    (`[land] history = "ccwuji"`) gets no wrapper. A manifest whose history shared's reader refuses fails the launch
    (history_ccwuji's ValueError)."""
    head = [f"{host.TOOL_DIR}/bin"]
    if host.land_v55(t) and not host.history_ccwuji(t):
        return [f"{host.TOOL_DIR}/share/jj-wrapper", *head]
    return head
