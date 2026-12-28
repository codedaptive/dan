from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.membership as landing_membership
import dan.landing.landing.unapproved as landing_unapproved
import dan.landing.moves.records as moves_records
import dan.landing.publication.followups as publication_followups
import dan.landing.publication.journal as publication_journal
import dan.landing.publication.reset as publication_reset
import dan.landing.publication.single as publication_single
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.publication import gate
from dan.landing.publication.die_if_checked_out import die_if_checked_out
from dan.landing.publication.heads_publish import publish_heads
from dan.landing.shared.commands import GATE, die
from dan.landing.shared.records import save_record
from dan.landing.validation.checkout import move_live_checkout
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def publish_batch(
    ports: LandingPorts,
    team: Team,
    rec: dict,
    folder: Path,
    step: str = "land-verdict",
    g7_passed: bool = False,
    comments_only: bool = False,
    no_new_failure: bool = False,
    published: str | None = None,
) -> None:
    base = team.m.get("base", "main")
    base_ref = f"refs/heads/{base}"
    expected = (recorded_positions(ports, team.dir / POSITIONS_FILE) or {}).get(base_ref)
    left, refused, target = [], None, published
    if published is None:
        left, refused, target = gate.publish(
            ports,
            team,
            rec,
            folder,
            expected,
            recheck=True,
            passed=g7_passed,
            comments=comments_only,
            no_new_failure=no_new_failure,
        )
    if published is not None:
        expected = rec["base"]
    if left:
        _without(ports, team, rec, left, folder, expected, step)
        return
    if refused:
        die_if_checked_out(ports, refused)
        publication_reset.reset_landing(ports, team, rec, folder, origin=refused.position, step=step)
        checks_owed.file_placeless(ports, team, rec)
        die(
            ports,
            f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
            f"the moved {base} (accept-positions), land the batch again: land-change --all",
            GATE,
        )
    record_positions(ports, team, {base_ref: target}, "publish")
    members = landing_membership.landing_members(rec)
    moves_records.mark_published_moves(ports, team, [member["zone"] for member in members])
    checks_owed.off_path_fix_forward(ports, team, rec, [], owe_only=True)
    checks_owed.file_placeless(ports, team, rec)
    if target != expected:
        move_live_checkout(ports, team, expected, target)
        publication_journal.pack_refs(ports, team)
    heads = publish_heads(ports, team, target)
    _publish_members(ports, team, members, rec, folder, step, target)
    if heads:
        raise SystemExit(heads)


def _publish_members(
    ports: LandingPorts, team: Team, members: list[dict], rec: dict, folder: Path, step: str, target: str
) -> None:
    for member in members:
        approval_storage.mark_approval_published(ports, team, member["zone"], member["commit"])
    landing = team.dir / LANDING_FILE
    shared = {
        "base": rec["base"],
        "time": rec["time"],
        **{k: rec[k] for k in rec.keys() & {"g7_tested", "result_ids"}},
    }
    exit_code = None
    for i, member in enumerate(members):
        record = {**member, **shared, "review_commit": member["commit"]}
        saved = False
        try:
            save_record(ports, landing, record)
            saved = True
            publication_single.publish_landing(
                ports, team, member["change_id"], record, folder, step, recheck=False, published=target, moves=False,
                heads=False,
            )
        except SystemExit as e:
            exit_code = e.code if exit_code is None else exit_code
        except BaseException:
            remaining = members[i + 1 :] if saved and not ports.files.exists(landing) else members[i:]
            publication_journal.save_unfinished_members(ports, team, rec, remaining, shared)
            raise
    first = members[0]
    try:
        publication_followups.queue_zone_moves(ports, team, first["zone"], first["change_id"], step)
    except SystemExit as e:
        exit_code = e.code if exit_code is None else exit_code
    if exit_code is not None:
        raise SystemExit(exit_code)


def _without(
    ports: LandingPorts, team: Team, rec: dict, left: list[dict], folder: Path, expected: str | None, step: str
) -> None:
    """The members in left and their set partners (members with the same "v55_set", §17: the set goes back whole)
    leave the batch: integration goes back to the recorded base (reset_landing, which owes rec's "g7_placeless" in
    OWED_FILE first), each leaving member's zone is told (_told) and one line printed per member, then the rest
    (members of no leaving set) land again from G6 (reland_rest, under step) and wait for a second G7 on their new tip
    (SPEC v5.5 §8 step 4); the owed failures wait for the next filing. No rest, or none of it lands again: the owed
    failures are filed to orc (file_placeless; a failed filing is one stderr line) and the publish refuses (exit 3),
    nothing left to publish."""
    members = landing_membership.landing_members(rec)
    sent = {member["change_id"] for member in left}
    sets = {member["v55_set"] for member in left if member.get("v55_set")}
    leaving = [member for member in members if member["change_id"] in sent or member.get("v55_set") in sets]
    position = publication_reset.reset_landing(ports, team, rec, folder, origin=expected or None, step=step)
    for member in leaving:
        team.notify(folders_coordinators.zone_coordinator(team, member["zone"]), "NOTE", _told(member, left))
        ports.emit(
            f"not published {member['change_id']}: integration back on {position}; back to zone/{member['zone']}"
        )
    rest = [member for member in members if member not in leaving]
    if rest and landing_unapproved.reland_rest(ports, team, rest, step=step):
        return
    checks_owed.file_placeless(ports, team, rec)
    why = (
        "none of the rest landed again, so nothing was left to publish"
        if rest
        else "nothing left in the batch to publish"
    )
    die(
        ports,
        f"publish refused: {', '.join(sorted(sent))} sent back, withdrawn or reworked after landing; integration reset "
        f"to {position}; {why}",
        GATE,
    )


def _told(member: dict, left: list[dict]) -> str:
    """What a leaving member's coordinator is told: why it was not published, or, for a set partner of a member in
    left, that it comes back with its set and which of its set's members left."""
    if any(other["change_id"] == member["change_id"] for other in left):
        return (
            f"{member['change_id']} was not published: it was sent back, withdrawn, or reworked and approved "
            "again at another commit after it landed. Sent back, it lands again once Kong approves it again; "
            "withdrawn, it is retired and the zone's next squash is a new change; reworked, its new commit "
            "lands at the next batch"
        )
    return (
        f"{member['change_id']} comes back with its set {member['v55_set']}: "
        + ", ".join(other["change_id"] for other in left if other.get("v55_set") == member["v55_set"])
        + " was sent back, withdrawn or reworked after it landed; the set lands again whole once that member is "
        "approved again or the set is ended"
    )
