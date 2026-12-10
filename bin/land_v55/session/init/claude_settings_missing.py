from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def claude_settings_missing(t: Team) -> str | None:
    """new-team.md step 9: the global settings allow the moot memory tools agents use daily and ask for none.

    Reads ~/.claude/settings.json at call time. It is in place when it parses as JSON, an entry of
    permissions.allow contains "moot_memory_search", and no entry of permissions.ask contains "moot_".
    The file is Bob's, so init only names what it must hold.
    """
    settings = host.Path.home() / ".claude" / "settings.json"
    try:
        permissions = host.json.loads(settings.read_text()).get("permissions") or {}
    except (OSError, ValueError):
        permissions = {}
    allowed = any("moot_memory_search" in entry for entry in permissions.get("allow") or [])
    asked = any("moot_" in entry for entry in permissions.get("ask") or [])
    if allowed and not asked:
        return None
    return ("step 9, settings: ~/.claude/settings.json (Bob's) must allow the moot memory tools agents use daily "
            "(for example mcp__plugin_mootx01_memory__moot_memory_search in permissions.allow) and ask for none of them")
