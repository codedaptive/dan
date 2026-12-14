from __future__ import annotations

from dan.manifest import launch

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_settings(t, name, display) -> dict:
    """The settings session `name` (shown as `display`) is started with, through claude's --settings."""
    # The manifest controls compaction and prompt caching. Remote control is a per-display machine setting.
    return launch.launch_settings(t.ledger(name), t.home, host.TOOL_DIR, t.compact_window_of(name),
                                  t.m.get("session_cache_ttl", "1h"), host.AUTO_MODE_ENVIRONMENT,
                                  display in host.os.environ.get("CODETEAM_RC_OFF", "").split(","))
