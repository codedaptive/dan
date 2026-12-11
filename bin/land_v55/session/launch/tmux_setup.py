from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tmux_setup():
    """Server-wide: clickable tabs and scrolling, and a mouse selection (or Enter
    in copy mode) copies to the macOS clipboard, so text copies like any window."""
    host.tmux("set-option", "-g", "mouse", "on")
    for table in ("copy-mode", "copy-mode-vi"):
        host.tmux("bind-key", "-T", table, "MouseDragEnd1Pane", "send-keys", "-X", "copy-pipe-and-cancel", "pbcopy")
        host.tmux("bind-key", "-T", table, "Enter", "send-keys", "-X", "copy-pipe-and-cancel", "pbcopy")
