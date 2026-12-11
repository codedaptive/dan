from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def approval_record(team: Team, zone: str, commit: str | None = None) -> dict | None:
    """The approval of the zone's squash out, from its records (zone_approvals). A record that another record names as
    its "previous" or "landed" is superseded, so the chain's newest link wins whatever the clocks say; among the records
    left, the newest by "approved" among those with the zone, else the old-form record whose "commit_id" is commit. If
    every record is superseded (a cycle), all of them are weighed by time. No records gives None. An "approved" that is
    not an ISO time sorts last among records of its kind, so an unreadable time never hides a readable record of that
    kind."""
    records = [record for _, record in host.zone_approvals(team, zone, commit)]
    superseded = {r[k] for r in records for k in ("previous", "landed") if r.get(k) not in (None, r.get("commit_id"))}
    current = [r for r in records if r.get("commit_id") not in superseded]
    return max(current or records, key=_newest, default=None)


def _newest(record: dict) -> tuple[bool, bool, float]:
    """The sort key: a record with a zone before an old-form one, then a readable "approved" before an unreadable one,
    then by that time (as a timestamp, so times written under different UTC offsets compare)."""
    try:
        when = host.dt.datetime.fromisoformat(record.get("approved")).timestamp()
    except (TypeError, ValueError):
        return "zone" in record, False, 0.0
    return "zone" in record, True, when
