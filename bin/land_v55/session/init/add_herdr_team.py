from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def add_herdr_team(manifest) -> list[str]:
    """List the team in the herdr plugin's teams.toml (docs/new-team.md step 11) through the loop's
    plugin.add_team.add_team, with autostart off, and say whether it was added or already present. manifest is the
    path as init was given it, unresolved, since check-team looks for that text. When the loop has no writer (the
    module or the function is missing), return the line init prints after "still to run: " instead."""
    try:
        add_team = host.loop_module("plugin.add_team").add_team
    except (ImportError, AttributeError):
        return [f"add {manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"]
    if add_team(manifest, autostart=False):
        host.say_line(f"herdr plugin: added {manifest}")
    else:
        host.say_line(f"herdr plugin: {manifest} already present")
    return []
