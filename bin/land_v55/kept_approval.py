from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def kept_approval(team: Team, zone: str, approved: str, current: str) -> tuple[str, str] | None:
    """Whether the approval of the zone's squash out at approved still holds at its commit current, as (how, since)
    for the re-record: ("re-record", approved) when the diff is unchanged since (settled S-3); ("re-record-fix",
    reviewed) when the approval (approval_record, with approved for an old-form record) records Kong's fix and
    `git diff` from the commit he reviewed to current (fix_diff) is exactly that fix, as text, so a save to the fix
    folder after the approval voids it; else None."""
    if host.codeteam_jj.unchanged_since(team.repo, current, approved):
        return "re-record", approved
    record = host.approval_record(team, zone, approved) or {}
    reviewed, fix = record.get("reviewed"), record.get("fix")
    if not (isinstance(reviewed, str) and isinstance(fix, str) and fix):
        return None
    if host.codeteam_jj.fix_diff(team.repo, reviewed, current) != fix:
        return None
    return "re-record-fix", reviewed
