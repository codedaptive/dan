from __future__ import annotations

import json
from pathlib import Path

import dan.landing.landing.membership as landing_membership
import dan.landing.moves.locks as moves_locks
from dan.buildq.read_json import read_json
from dan.landing.approval.records import approval_record, fix_record, zone_approvals
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.records.record_result import record_result
from dan.landing.records.result_at import result_at
from dan.landing.shared.commands import now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def waiting_landing(ports: LandingPorts, team: Team) -> list[str]:
    """The change IDs that wait for a verdict in LANDING_FILE (landing_members: the one landing, or a batch's members
    in approval order), [] when no landing waits."""
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        return []
    return [
        member["change_id"] for member in landing_membership.landing_members(json.loads(ports.files.read_text(path)))
    ]


def save_withdrawal(ports: LandingPorts, team: Team, rec: dict) -> Path:
    """Save the withdrawal record rec as withdrawn/<its change_id>.json in the team folder; return that path."""
    folder = team.dir / "withdrawn"
    ports.files.ensure_folder(folder)
    path = folder / f"{rec['change_id']}.json"
    save_record(ports, path, rec)
    return path


def drop_squash_review(ports: LandingPorts, team: Team, zone: str, commit: str, change_id: str) -> None:
    """Remove the approval of the zone's squash out (drop_approval, with commit for an old-form record) and the
    change's sent-back record, either of which may be absent, so land-change finds no approval and show
    --since-approval has no review to compare with. drop_approval takes the approvals lock itself; the record is then
    removed under that lock in a block of its own, since the flock is not re-entrant."""
    drop_approval(ports, team, zone, commit)
    with moves_locks.approvals_lock(ports, team):
        ports.files.remove(team.dir / "sent-back" / f"{change_id}.json", missing_ok=True)


def approved_commit(ports: LandingPorts, team: Team, zone: str, commit: str | None = None) -> str | None:
    """The commit ID the approval of the zone's squash out names (approval_record, with commit for an old-form record),
    or None when it has none."""
    return (approval_record(ports, team, zone, commit) or {}).get("commit_id")


def save_approval(
    ports: LandingPorts, team: Team, zone: str, commit_id: str, how: str, previous: str | None, fix: dict | None = None
) -> None:
    """Write the approval of the zone's squash out at commit_id, approvals/<commit_id>.json, then remove the records it
    replaces: the zone's other unpublished records, except those kept below, and the old-form record at previous. A
    plain "re-record" (the same patch at a new commit, SPEC v5.5 §7 step 4) keeps the zone's records at a member
    commit of the waiting landing (LANDING_FILE), so G8 still finds the landed commit approved, and writes "landed":
    the replaced record's "landed", else the lowest kept commit; mark_approval_published marks the record with it.
    fix is the fix part of the record (fix_record: Kong's reviewed commit, his fix's diff, its request and tip),
    written when given; without it a re-record (any how but "review") carries the fix part of the record it replaces
    (approval_record at previous), and a plain "review" writes none. When a plain "re-record" moves a record whose
    reviewed is previous (the fix not folded yet, the squash moved unchanged), reviewed moves with it to commit_id. A
    record with no fix part and no landed has only the five base keys."""
    record = {"commit_id": commit_id, "zone": zone, "approved": now(ports), "how": how, "previous": previous}
    replaced = (approval_record(ports, team, zone, previous) or {}) if how != "review" else {}
    fix = fix_record(replaced if fix is None else fix)
    if how == "re-record" and "reviewed" in fix and fix["reviewed"] == previous:
        fix["reviewed"] = commit_id
    others = zone_approvals(ports, team, zone, previous)
    kept = _kept(ports, team, others) if how == "re-record" else set()
    landed = (replaced.get("landed") or min(kept)) if kept else None
    record.update(fix)
    if landed is not None:
        record["landed"] = landed
    folder = team.dir / "approvals"
    ports.files.ensure_folder(folder)
    path = folder / f"{commit_id}.json"
    save_record(ports, path, record)
    _remove_replaced(ports, team, zone, path, others, kept)


def _remove_replaced(
    ports: LandingPorts, team: Team, zone: str, path: Path, others: list[tuple[Path, dict]], kept: set[str]
) -> None:
    removed = [(other, row) for other, row in others if other != path and row.get("commit_id") not in kept]
    for other, _ in removed:
        ports.files.remove(other, missing_ok=True)
    if not removed or kept:
        return
    for commit in _kept(ports, team, removed):
        prior = result_at(ports, team, zone, "approval", commit)
        record_result(
            ports, team, "approval", "fail", commit, zone, "codeteam-land",
            [f"land/approvals/{path.name}"], prior and prior["id"],
        )


def _kept(ports: LandingPorts, team: Team, others: list[tuple[Path, dict]]) -> set[str]:
    """The commits of others that are a member commit of the waiting landing (team.dir / LANDING_FILE, landing_members);
    none when there is no waiting landing or its record is not a JSON object."""
    rec = read_json(ports.files, team.dir / LANDING_FILE)
    if not isinstance(rec, dict):
        return set()
    return (
        {approval.get("commit_id") for _, approval in others}
        & {member.get("commit") for member in landing_membership.landing_members(rec)}
    ) - {None}


def drop_approval(ports: LandingPorts, team: Team, zone: str, commit: str | None = None) -> None:
    """Remove the approval of the zone's squash out (zone_approvals): the zone's unpublished records and the old-form
    record at commit, so land-change --all finds no approval for it until Kong approves again. The removal runs under
    approvals_lock, so a moved zone's re-record (rerecord_if_approved) sees it and does not bring the approval back."""
    with moves_locks.approvals_lock(ports, team):
        for path, _ in zone_approvals(ports, team, zone, commit):
            ports.files.remove(path, missing_ok=True)


def mark_approval_published(ports: LandingPorts, team: Team, zone: str, commit: str) -> None:
    """Set "published": true on this squash's approval: the zone's unpublished approval records at `commit`, and those
    whose "landed" is `commit` (a re-record saved while a landing at `commit` waited, save_approval), so the zone's next
    squash out needs an approval of its own. Old-form records are left: they never match by zone."""
    for path, record in zone_approvals(ports, team, zone):
        if commit in (record.get("commit_id"), record.get("landed")):
            save_record(ports, path, {**record, "published": True})
