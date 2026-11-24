from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_approval(team: Team, zone: str, commit_id: str, how: str, previous: str | None, reviewed: str | None = None,
                  fix: str | None = None) -> None:
    """Write the approval of the zone's squash out at commit_id, approvals/<commit_id>.json, then remove the records it
    replaces: the zone's other unpublished records and the old-form record at previous. reviewed and fix (the commit
    Kong reviewed and the diff of his fix on it, as the text interdiff prints once folded) are written when given; when
    neither is, a re-record (any how but "review") carries them from the record it replaces (approval_record at
    previous), and a plain "review" drops them. A record with neither has only the five base keys."""
    record = {"commit_id": commit_id, "zone": zone, "approved": host.now(), "how": how, "previous": previous}
    if reviewed is None and fix is None and how != "review":
        replaced = host.approval_record(team, zone, previous) or {}
        reviewed, fix = replaced.get("reviewed"), replaced.get("fix")
    record.update({key: value for key, value in (("reviewed", reviewed), ("fix", fix)) if value is not None})
    folder = team.dir / "approvals"
    folder.mkdir(exist_ok=True)
    path = folder / f"{commit_id}.json"
    host.save_record(path, record)
    # Removed after the write, so a reader never finds the zone with no approval in between.
    for other, _ in host.zone_approvals(team, zone, previous):
        if other != path:
            other.unlink(missing_ok=True)
