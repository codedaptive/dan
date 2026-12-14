from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def hand_step_missing(t: Team) -> str | None:
    """The first new-team.md hand step not in place: mission (step 1), repo and gh (step 2), ~/.claude settings
    (step 9). Init cannot do these itself, so it stops before any write with the one line saying what to supply;
    the checks after a miss are not run. The settings step is a new team's only (Bob, 2026-12-13: adding a lane to a
    running team does not wait on it; its agents already run).
    """
    new = not t.sessions_file.exists()
    checks = (host.mission_missing, host.repo_access_missing) + ((host.claude_settings_missing,) if new else ())
    for check in checks:
        line = check(t)
        if line is not None:
            return line
    return None
