from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def windows_mode():
    """windows.toml `mode`: "terminal" (a Terminal window per session, in its
    group's profile) or "tmux" (a tab per session in its group's tmux session)."""
    if not host.WINDOWS_FILE.exists():
        return "tmux"
    return host.tomllib.loads(host.WINDOWS_FILE.read_text()).get("mode", "tmux")
