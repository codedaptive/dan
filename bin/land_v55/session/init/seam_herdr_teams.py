from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def seam_herdr_teams(t) -> str:
    """A seam for new-team.md step 11's herdr plugin listing the team: it returns the line init prints after
    "still to run: " and writes nothing, because loop's teams.toml writer is not on main yet; it is wired in a
    follow-up."""
    return f"add {t.manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"
