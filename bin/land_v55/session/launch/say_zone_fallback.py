from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def say_zone_fallback(t, name, rec) -> None:
    """When lane `name` (manifest record `rec`) starts in its lane folder because its zone folder is not ready
    (zone_fallback), print `lane <name>: zone folder <zone> is not ready; the session starts in <lane folder> instead`
    on stderr; else print nothing. cmd_launch calls it when it launches a session, and the v2 loop
    (team_write_launch_script.py) is to call it too, so the wording lives here only."""
    fallback = host.zone_fallback(t, name, rec)
    if fallback:
        print(f"lane {name}: zone folder {fallback[0]} is not ready; the session starts in {fallback[1]} instead",
              file=host.sys.stderr)
