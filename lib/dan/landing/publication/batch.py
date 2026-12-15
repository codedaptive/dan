from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.commits as checks_commits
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
from dan.landing.records.evidence import integration_proven
from dan.landing.shared.commands import GATE, die
from dan.landing.shared.records import save_record
from dan.landing.validation.checkout import move_live_checkout
from dan.manifest.landing import jin2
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
    """G8 for a batch record (SPEC v5.5 §8 step 4; its callers hold the landing lock). First, on a team that runs
    ccjin, G8 asks once for the batch (integration_proven), outside the approvals lock, and its "g8" goes to each
    member's record; integration's tip then gets its evidence once (record_publish_evidence: refused, exit 3, base
    unmoved). Then, in one holding of approvals_lock (so a send-back or withdraw lands either before the read or after
    base has moved), the review is read again and, when no member left it, base moves once, to integration, only if
    it is still where this tool recorded it; nothing else runs under the lock. When a member was sent back, withdrawn
    or reworked after it landed (unapproved_members), base does not move; once the lock is released that member and
    its set partners (the batch's members with its "v55_set") leave (_without) and the rest land again from G6
    (reland_rest: they wait for a second G7), or, with no rest or none of it landing again, the publish refuses
    (exit 3). Moved, the new position is recorded, each member zone is marked published in the moves record
    (mark_published_moves), so every member zone that moves (zone_movers: a zwt folder or a zone/<zone> branch) moves
    as published, the placeless failures rec carries in "g7_placeless" move to OWED_FILE (off_path_fix_forward with
    owe_only, uncaught, before any member overwrites LANDING_FILE) and are filed to orc (file_placeless; members'
    records never carry them; a failed filing is one stderr line, the publish stands, and it and the rest stay in
    OWED_FILE for the next filing, a member's included), the held G9 set is dropped if
    the batch's G7 receipts commit took it (drop_taken_receipts), and, when
    base moved from its recorded position, the team's live checkout moves onto base and, once it has moved, its loops
    restart, its landing runners are asked to restart and, in codeteam's own checkout, the build queue's restart is
    requested (move_live_checkout) if the diff from the recorded base touches their code (or there is no recorded base,
    or the diff or a program file cannot be read); each member's own approval (this squash's approval) is marked
    published (mark_approval_published). Refused: once the lock is released, integration goes back to the base where it
    is now (reset_landing) and the batch lands again from G6 after accept-positions (exit 3).
    After base moves, pack_refs runs `git pack-refs --all`; a failure prints one stderr line.
    The tested tip saved before the move follows each member into LANDING_FILE, with the batch's G7 receipts commit
    if any, but not its held set. Each goes to publish_landing with recheck=False, the new base (published=) and
    moves=False, so it publishes nothing again: it writes the member's PUBLISHED_FILE row, removes LANDING_FILE,
    prints `published <id> ...` and runs §9 for the member. After all rows, queue_zone_moves runs one pass for the
    batch using the first member's zone and change, or queues it until the landing lock is released. A member's
    SystemExit does not stop later members or the moves. The first exit code from a member or inline moves is then
    raised. On a member error, LANDING_FILE saves one unfinished member as its own record or two or more as a batch
    without placeless failures or the held set, so `land-verdict pass` finishes them. A failed save prints one line
    to stderr before the original error is raised.
    Refused, or nothing left to publish without the members that left, the
    placeless failures are moved to OWED_FILE and filed before the exit (one that raises is one stderr line and stays
    there, and the refusal follows).
    Each member's call names its own change ID, and its record carries review_commit, its own squash commit, so the
    review request reads that member's diff, not the batch's.
    `published`, the commit Wuji already moved base to (wuji_published), finishes a batch whose bookkeeping never ran:
    no evidence is recorded, nothing runs under approvals_lock and nothing is published again; base is taken as moved
    to it from the batch's base, and the rest runs as above, each member's publish_landing given the same commit so it
    publishes nothing either."""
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
    elif not jin2(team.m):
        integration_proven(ports, team, rec, folder)
    if published is not None:
        expected = rec["base"]
    if left:
        _without(ports, team, rec, left, folder, expected, step)
        return
    if refused:
        publication_reset.reset_landing(ports, team, rec, folder, origin=refused.position, step=step)
        checks_owed.file_placeless(ports, team, rec)
        die(
            ports,
            f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
            f"the moved {base} (accept-positions), land the batch again from G6: land-change --all",
            GATE,
        )
    record_positions(ports, team, {base_ref: target}, "publish")
    members = landing_membership.landing_members(rec)
    moves_records.mark_published_moves(ports, team, [member["zone"] for member in members])
    checks_owed.off_path_fix_forward(ports, team, rec, [], owe_only=True)
    checks_owed.file_placeless(ports, team, rec)
    if not jin2(team.m):
        checks_commits.drop_taken_receipts(ports, team, rec)
    if target != expected:
        move_live_checkout(ports, team, expected, target)
        publication_journal.pack_refs(ports, team)
    _publish_members(ports, team, members, rec, folder, step, target)


def _publish_members(
    ports: LandingPorts, team: Team, members: list[dict], rec: dict, folder: Path, step: str, target: str
) -> None:
    for member in members:
        approval_storage.mark_approval_published(ports, team, member["zone"], member["commit"])
    landing = team.dir / LANDING_FILE
    shared = {
        "base": rec["base"],
        "time": rec["time"],
        **{k: rec[k] for k in rec.keys() & {"g8", "g7_tested", "result_ids"}},
    }
    if "g7_receipts" in rec:
        shared["g7_receipts"] = {"commit": rec["g7_receipts"]["commit"]}
    exit_code = None
    for i, member in enumerate(members):
        record = {**member, **shared, "review_commit": member["commit"]}
        saved = False
        try:
            save_record(ports, landing, record)
            saved = True
            publication_single.publish_landing(
                ports, team, member["change_id"], record, folder, step, recheck=False, published=target, moves=False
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
