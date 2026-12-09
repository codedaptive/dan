from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def save_approval(team: Team, zone: str, commit_id: str, how: str, previous: str | None, reviewed: str | None = None,
                  fix: str | None = None) -> None:
    """Write the approval of the zone's squash out at commit_id, approvals/<commit_id>.json, then remove the records it
    replaces: the zone's other unpublished records, except those kept below, and the old-form record at previous. A
    plain "re-record" (the same patch at a new commit, SPEC v5.5 §7 step 4) keeps the zone's records at a member
    commit of the waiting landing (LANDING_FILE), so G8 still finds the landed commit approved, and writes "landed":
    the replaced record's "landed", else the lowest kept commit; mark_approval_published marks the record with it.
    reviewed and fix (the commit Kong reviewed and the diff of his fix on it, as the text interdiff prints once folded)
    are written when given; when neither is, a re-record (any how but "review") carries them from the record it
    replaces (approval_record at previous), and a plain "review" drops them. A record with none of the three has only
    the five base keys."""
    record = {"commit_id": commit_id, "zone": zone, "approved": host.now(), "how": how, "previous": previous}
    replaced = (host.approval_record(team, zone, previous) or {}) if how != "review" else {}
    if reviewed is None and fix is None:
        reviewed, fix = replaced.get("reviewed"), replaced.get("fix")
    others = host.zone_approvals(team, zone, previous)
    kept = _kept(team, others) if how == "re-record" else set()
    landed = (replaced.get("landed") or min(kept)) if kept else None
    record.update({key: value for key, value in (("reviewed", reviewed), ("fix", fix), ("landed", landed))
                   if value is not None})
    folder = team.dir / "approvals"
    folder.mkdir(exist_ok=True)
    path = folder / f"{commit_id}.json"
    host.save_record(path, record)
    # Removed after the write, so a reader never finds the zone with no approval in between.
    for other, approval in others:
        if other != path and approval.get("commit_id") not in kept:
            other.unlink(missing_ok=True)


def _kept(team: Team, others: list[tuple[Path, dict]]) -> set[str]:
    """The commits of others that are a member commit of the waiting landing (team.dir / LANDING_FILE, landing_members);
    none when there is no waiting landing or its record is not a JSON object."""
    rec = host.json_or_none(team.dir / host.LANDING_FILE)
    if not isinstance(rec, dict):
        return set()
    return ({approval.get("commit_id") for _, approval in others}
            & {member.get("commit") for member in host.landing_members(rec)}) - {None}
