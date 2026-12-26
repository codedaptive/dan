from __future__ import annotations

import datetime as dt
from pathlib import Path

from dan.buildq.read_json import read_json
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def approval_files(ports: LandingPorts, team: Team) -> list[tuple[Path, dict]]:
    """Each approval record in approvals/ with its path, in name order: approvals/<commit_id>.json, and an old-form
    approvals/<change_id>.json written before approvals were keyed by commit. A file that cannot be read, is not JSON or
    is not a JSON object is left out; no folder is no records."""
    found = []
    for path in sorted(ports.files.glob((team.dir / "approvals"), "*.json")):
        record = read_json(ports.files, path)
        if isinstance(record, dict):
            found.append((path, record))
    return found


def zone_approvals(ports: LandingPorts, team: Team, zone: str, commit: str | None = None) -> list[tuple[Path, dict]]:
    """The approval records (approval_files) that stand for the zone's squash out: each whose "zone" is zone and that is
    not "published": true, and an old-form record (no "zone" key, keyed by change ID) whose "commit_id" is commit. An
    old-form record matches only at its own commit, so one at an earlier commit of a moved squash goes to Kong again."""
    return [
        (path, record)
        for path, record in approval_files(ports, team)
        if (record.get("zone") == zone and record.get("published") is not True)
        or ("zone" not in record and commit is not None and record.get("commit_id") == commit)
    ]


def approval_record(ports: LandingPorts, team: Team, zone: str, commit: str | None = None) -> dict | None:
    """The approval of the zone's squash out, from its records (zone_approvals). A record that another record names as
    its "previous" or "landed" is superseded, so the chain's newest link wins whatever the clocks say; among the records
    left, the newest by "approved" among those with the zone, else the old-form record whose "commit_id" is commit. If
    every record is superseded (a cycle), all of them are weighed by time. No records gives None. An "approved" that is
    not an ISO time sorts last among records of its kind, so an unreadable time never hides a readable record of that
    kind."""
    records = [record for _, record in zone_approvals(ports, team, zone, commit)]
    superseded = {r[k] for r in records for k in ("previous", "landed") if r.get(k) not in (None, r.get("commit_id"))}
    current = [r for r in records if r.get("commit_id") not in superseded]
    return max(current or records, key=approval_order, default=None)


def approval_order(record: dict) -> tuple[bool, bool, float]:
    """The sort key: a record with a zone before an old-form one, then a readable "approved" before an unreadable one,
    then by that time (as a timestamp, so times written under different UTC offsets compare)."""
    try:
        when = dt.datetime.fromisoformat(record.get("approved")).timestamp()
    except (TypeError, ValueError):
        return "zone" in record, False, 0.0
    return "zone" in record, True, when


# The keys an approval with Kong's fix carries (SPEC v5.5 §7 step 3, §11 "Kong's fold"): the commit he reviewed, the
# text of `git diff` from his fix folder's start commit to its tip, the fix request's name and that tip.
_KEYS = ("reviewed", "fix", "fix_request", "fix_tip")


def fix_record(source: dict) -> dict:
    """The fix part of an approval record, from source: each of reviewed, fix, fix_request and fix_tip that source
    holds with a value other than None. approve --with-fix builds it from what it resolved; save_approval takes it
    from the record a re-record replaces. A source with none of the four keys gives {}."""
    return {key: source[key] for key in _KEYS if source.get(key) is not None}
