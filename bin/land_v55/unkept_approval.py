from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unkept_approval(team: Team, zone: str, change_id: str, commit: str | None) -> str | None:
    """Why the zone's approval is not passed to the move of its squash out (change_id, whose commit squash_commit
    resolved to commit, None when it found no single one), for move_zones_onto to print after "approval not
    re-recorded: "; None when the zone has no approval record (approval_record) or the record stands for commit (it
    names commit, or commit was made at or after it). The approval keeps forward only (standing_approval), so a commit
    made before it, or one whose order against it cannot be read, is named here."""
    record = host.approval_record(team, zone, commit)
    if record is None:
        return None
    if commit is None:
        return f"squash_commit found no single commit for {change_id}"
    if record.get("commit_id") == commit:
        return None
    match host.made_after_approval(team, record, commit):
        case False:
            order = f"{commit} was made before it"
        case None:
            order = f"the order of {commit} against it cannot be read"
        case _:
            return None
    return f"standing_approval found none for {commit} (the approval names {record.get('commit_id')}; {order})"
