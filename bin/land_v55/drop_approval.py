from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_approval(team: Team, zone: str, commit: str | None = None) -> None:
    """Remove the approval of the zone's squash out (zone_approvals): the zone's unpublished records and the old-form
    record at commit, so land-change --all finds no approval for it until Kong approves again. The removal runs under
    approvals_lock, so a moved zone's re-record (rerecord_if_approved) sees it and does not bring the approval back."""
    with host.approvals_lock(team):
        for path, _ in host.zone_approvals(team, zone, commit):
            path.unlink(missing_ok=True)
