from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def made_after_approval(team: Team, record: dict, commit: str) -> bool | None:
    """Whether commit was made at or after the record's approval: its committer time (commit_times) against the
    record's "approved" ISO time, compared as timestamps so times written under different UTC offsets compare. True
    when at or after, False when earlier, None when either time cannot be read: commit is empty, git fails (out exits
    through die, so SystemExit) or cannot start (OSError: no such repo folder), the commit has no time, or "approved"
    is missing, not a string, not ISO, or has no UTC offset. check_landing_approval and rerecord_approval refuse a None with their own messages; standing_approval
    keeps no approval for anything but True."""
    if not commit:
        return None
    try:
        made = host.commit_times(team, [commit])[commit]
    except (SystemExit, OSError, ValueError, IndexError, KeyError):
        return None
    approved = record.get("approved")
    if not isinstance(approved, str):
        return None
    try:
        when = host.dt.datetime.fromisoformat(approved)
    except ValueError:
        return None
    if when.utcoffset() is None:
        return None
    return made >= when.timestamp()
