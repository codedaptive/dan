from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def mark_approval_published(team: Team, zone: str, commit: str) -> None:
    """Set "published": true on this squash's approval: the zone's unpublished approval records at `commit`, and those
    whose "landed" is `commit` (a re-record saved while a landing at `commit` waited, save_approval), so the zone's next
    squash out needs an approval of its own. Old-form records are left: they never match by zone."""
    for path, record in host.zone_approvals(team, zone):
        if commit in (record.get("commit_id"), record.get("landed")):
            host.save_record(path, {**record, "published": True})
