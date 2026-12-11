from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def standing_approval(team: Team, zone: str, commit: str | None) -> dict | None:
    """The zone's approval record (approval_record, with commit for an old-form record) when it still stands for
    commit: it names commit, or commit was made at or after it (made_after_approval True) and kept_approval keeps it
    (its own patch is the approved one's, or only Kong's recorded fix since), so added work does not inherit it; a
    library failure in that check keeps nothing. None when it does not, when there is no record, and for an empty commit (a divergent squash), which reads
    nothing. The approval keeps forward only: a commit made before it, or one whose order against it cannot be read,
    does not inherit it."""
    if not commit:
        return None
    record = host.approval_record(team, zone, commit)
    if record is None:
        return None
    approved = record.get("commit_id")
    if approved == commit:
        return record
    if host.made_after_approval(team, record, commit) is not True:
        return None
    try:
        return record if host.kept_approval(team, zone, approved, commit) else None
    except host.codeteam_jj.JjError:
        return None
