from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_roles(t: Team, args):
    """Re-render every session's role file from the templates. Sessions read
    the new text at their next start or when told to re-read it. Also provisions eligible existing
    folders' .claude and creates missing managed assistants' v5 session folders (relink_claude)."""
    host.render_roles(t, host.load_team(t))
