from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def approved_commit(team: Team, zone: str, commit: str | None = None) -> str | None:
    """The commit ID the approval of the zone's squash out names (approval_record, with commit for an old-form record),
    or None when it has none."""
    return (host.approval_record(team, zone, commit) or {}).get("commit_id")
