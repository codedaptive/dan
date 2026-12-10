from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def made_after_approval(team: Team, record: dict, commit: str) -> bool:
    """Whether commit was made at or after the record's approval: its committer time (commit_times) against the
    record's "approved" ISO time, compared as timestamps so times written under different UTC offsets compare. False
    when either cannot be read: git fails (out exits through die, so SystemExit), the commit has no time, or
    "approved" is missing, not a string, not ISO, or has no UTC offset. check_landing_approval, batch_queue and the
    zone move (move_zones_onto) never let a commit made before the approval inherit it."""
    try:
        made = host.commit_times(team, [commit])[commit]
    except (SystemExit, ValueError, IndexError, KeyError):
        return False
    approved = record.get("approved")
    if not isinstance(approved, str):
        return False
    try:
        when = host.dt.datetime.fromisoformat(approved)
    except ValueError:
        return False
    return when.utcoffset() is not None and made >= when.timestamp()
