from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def mark_approval_published(team: Team, zone: str) -> None:
    """Set "published": true on the zone's unpublished approval records once its squash is published, so the zone's
    next squash out needs an approval of its own. Old-form records are left: they never match by zone."""
    for path, record in host.zone_approvals(team, zone):
        host.save_record(path, {**record, "published": True})
