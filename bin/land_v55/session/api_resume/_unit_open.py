from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _unit_open(team, branch) -> bool:
    """A unit worktree's branch (unit/<lane>/<feature>) whose feature is not approved: its work is still
    going on, maybe by a lead that is a subagent of the coordinator. Such a process's working directory is
    the coordinator's, so _someone_inside cannot see it, and a unit cut from the lane tip has no commit of
    its own until the lead's first one, so it looks landed (CW3 again, tooling 2026-10-28). Only approval
    (retire_approved) or `codeteam retire` removes it."""
    if not branch.startswith("unit/"):
        return False
    f = branch.rsplit("/", 1)[-1]
    return not team.get("features", {}).get(f, {}).get("approved")
