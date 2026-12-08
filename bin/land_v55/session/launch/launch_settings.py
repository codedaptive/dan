from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_settings(t, name, display) -> dict:
    """The settings session `name` (shown as `display`) is started with, through claude's --settings."""
    # Auto memory is per repository, shared by every worktree; each session
    # gets its own in its ledger instead.
    settings = {"autoMemoryDirectory": str(t.ledger(name) / "memory" / "auto"),
                # isolation: worktree cuts request worktrees from the session's own head
                "worktree": {"baseRef": "head"},
                # Metrics plus the oldest open question for the user.
                "statusLine": {"type": "command",
                               "command": f"'{host.TOOL_DIR / 'bin' / 'codeteam-statusline'}' '{t.home / 'questions.md'}'"}}
    # Auto-compaction: Claude Code's default unless the manifest sets a window
    # (Bob, 2026-10-25). Subagents inherit this window; their agent file can only lower it.
    if t.compact_window_of(name):
        settings["autoCompactWindow"] = t.compact_window_of(name)
    # Prompt cache: every codeteam-launched session (orchestrator, designer, staff,
    # zone coordinators) is long-running and wakes on mail, so it gets the 1-hour
    # cache; subagents keep Claude Code's 5-minute default (Bob, 2026-10-25).
    # A manifest can set session_cache_ttl = "5m" to turn this off.
    settings["promptCacheTtl"] = t.m.get("session_cache_ttl", "1h")
    # Auto mode's classifier blocked lanes' normal accept step (squash, then
    # push-up to exchange) several times (2026-10-24). It reads autoMode only from
    # user settings or --settings, so each session is told here what the team's
    # infrastructure and workflow are. Prose, read by the classifier.
    settings["autoMode"] = {"environment": ["$defaults"] + host.AUTO_MODE_ENVIRONMENT}
    if display in host.os.environ.get("CODETEAM_RC_OFF", "").split(","):
        settings["remoteControlAtStartup"] = False
    return settings
