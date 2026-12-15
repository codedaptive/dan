from __future__ import annotations

import json
from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.commits as checks_commits
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.folders.sets as folders_sets
import dan.landing.publication.followups as publication_followups
import dan.landing.publication.journal as publication_journal
import dan.landing.publication.reset as publication_reset
import dan.landing.publication.rows as publication_rows
from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.documents.queue import queue_docs_job
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
    SETS_FILE,
)
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.publication import gate
from dan.landing.reach.dependencies import reach
from dan.landing.records.evidence import integration_proven
from dan.landing.review.publications import ask_review
from dan.landing.shared.commands import GATE, die
from dan.landing.shared.findings import file_held_findings
from dan.landing.validation.checkout import move_live_checkout
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def publish_landing(
    ports: LandingPorts,
    team: Team,
    change: str,
    rec: dict,
    folder: Path,
    step: str = "land-verdict",
    recheck: bool = True,
    g7_passed: bool = False,
    comments_only: bool = False,
    no_new_failure: bool = False,
    published: str | None = None,
    moves: bool = True,
) -> None:
    """G8 (callers hold the landing lock): on a ccjin team rec first gets "g8" (integration_proven), outside the
    approvals lock; integration's tip then gets its evidence (record_publish_evidence: refused, exit 3, base unmoved).
    Then, in one holding of approvals_lock (so a send-back or withdraw lands either before the read or after base has
    moved), with recheck the review is read again and, when it stands, base moves to integration only if it is still
    where this tool recorded it; nothing else runs under the lock. A change sent back, withdrawn, or reworked and
    approved again at another commit after it landed (unapproved_members) is not published: once the lock is released
    integration goes back to the recorded base (reset_landing), the zone's coordinator is told it lands again once Kong
    approves it again (sent back), is retired (withdrawn: its next squash is a new change) or lands at its new commit
    in the next batch (reworked), and the publish refuses (exit 3) with base unmoved. publish_batch
    passes recheck=False and published=target for each member, so it neither takes the approvals lock nor moves base
    again. A refused move (base moved): once the lock is released integration goes back to the base where it is now and
    the change lands again from G6 after accept-positions (exit 3): base is not recorded, so the next land-change stops
    at the §14.1 guard (exit 5) until the orchestrator accepts the moved base. A publish
    that fails any other way (a JjError or ValueError, exit 1 through jj_failures) leaves the landing waiting in
    LANDING_FILE with integration on the landed merge and base unmoved, or already on that merge when only the read-back
    after the move failed. The tested tip is saved before base moves. `land-verdict <change> pass` retries the publish
    or finishes a matching move without duplicating the change's row at that commit. Published, the held G9 set
    goes if G7's commit took it (drop_taken_receipts), and when this publish moved base from its recorded position (a
    batch member's does not) the live checkout moves onto base and, once it has moved, its loops restart, its landing
    runners are asked to restart and, in codeteam's own checkout, the build queue's restart is requested
    (move_live_checkout) if the diff from the recorded
    base touches their code (or there is no recorded base, or the diff or a program file cannot be read).
    After move_live_checkout, pack_refs runs `git pack-refs --all`; a failure prints one stderr line.
    Then this squash's approval is marked published (mark_approval_published), so the next squash needs its own, and the change's
    PUBLISHED_FILE row (published_row) names the commit base moved to and the integration commit its own land made
    (`landed`, the record's position): a batch's members share the commit and keep their own lands, which bisect_blame
    searches. Once `published <id>` is printed, when that row leaves every member of a landing set holding rec's zone
    published (set_published), the set ends (_end_published_set), so a batch's last member ends it. Then §9: the
    findings and slow-tests follow-ups the change fixes are closed, then those of every earlier published change whose
    entry is still in FIXES_FILE (close_published_fixes; a failed close is one stderr line), the zone's
    held security findings are filed on the change as fix-forwards (file_held_findings, which never raises), each zone
    that reach names for the changed list from the record's base, other than the publishing one, gets a NOTE at its
    coordinator (a failed reach is one stderr line), and the reviewers after publish are asked to read it (ask_review,
    which never raises), and the placeless failures rec carries in "g7_placeless", with any an earlier landing left
    in OWED_FILE, are filed to orc (file_placeless: rec's were moved to OWED_FILE, with off_path_fix_forward's
    owe_only, before LANDING_FILE was removed, so a raise after the removal leaves them owed; a failed filing is one
    stderr line, and it and the rest stay in OWED_FILE for the next filing; refused as sent back, withdrawn or
    reworked, or as base moved, they are filed before the exit, a failed filing again one stderr line before the
    refusal, and on any other refusal or failure none is). With moves=False, publish_batch handles the moves
    once after all member rows. Otherwise the zones move, naming rec's zone as the published one, and each other zone the moves record marks published (a
    batch's member zones) moving alone as published (move_published_zones: the publish stands when they fail: exit 1
    for a JjError, value or OS error, else the error is raised; no zone folder is cleaned,
    SPEC-build-output-clean §2). Under moves_after_lock (the team carries zone_moves_after_lock) the moves are queued
    there instead and run once the landing lock is released. `step`
    (land-change or land-verdict) names the move-failure message and is the `by` the reset records.
    `published`, the commit Wuji already moved base to (wuji_published), resumes unfinished bookkeeping:
    no evidence is recorded, nothing runs under approvals_lock and nothing is published again; base is taken as
    moved to it, from the record's base with recheck (accept-positions may already have recorded it), else from the
    recorded position, and everything after the move runs as above."""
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
            recheck=recheck,
            passed=g7_passed,
            comments=comments_only,
            no_new_failure=no_new_failure,
        )
    elif not jin2(team.m):
        integration_proven(ports, team, rec, folder)
    if published is not None and recheck:
        expected = rec["base"]
    if left:
        position = publication_reset.reset_landing(ports, team, rec, folder, origin=expected or None, step=step)
        checks_owed.file_placeless(ports, team, rec)
        team.notify(
            folders_coordinators.zone_coordinator(team, rec["zone"]),
            "NOTE",
            f"{rec['change_id']} was not published to {base}: it was sent back, withdrawn, or reworked and "
            "approved again at another commit after it landed. Sent back, it lands again once Kong approves it "
            "again; withdrawn, it is retired and the zone's next squash is a new change; reworked, its new "
            "commit lands at the next batch",
        )
        die(
            ports,
            f"publish refused: {rec['change_id']} was sent back, withdrawn, or reworked and approved again at "
            f"another commit after it landed; integration reset to {position}; sent back, it lands again once Kong "
            "approves it again; withdrawn, it is retired and the zone's next squash is a new change; reworked, its "
            "new commit lands at the next batch",
            GATE,
        )
    if refused:
        publication_reset.reset_landing(ports, team, rec, folder, origin=refused.position, step=step)
        checks_owed.file_placeless(ports, team, rec)
        die(
            ports,
            f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
            f"the moved {base} (accept-positions), land it again from G6: land-change {rec['change_id']}",
            GATE,
        )
    record_positions(ports, team, {base_ref: target}, "publish")
    if not jin2(team.m):
        checks_commits.drop_taken_receipts(ports, team, rec)
    if target != expected:
        move_live_checkout(ports, team, expected, target)
        publication_journal.pack_refs(ports, team)
    approval_storage.mark_approval_published(ports, team, rec["zone"], rec["commit"])
    row = publication_rows.published_row(ports, rec, target, folder)
    publication_journal.append_published_row(ports, team, row)
    queue_docs_job(ports, team, rec, target, row, folder)
    checks_owed.off_path_fix_forward(ports, team, rec, [], owe_only=True)
    ports.files.remove(team.dir / LANDING_FILE)
    ports.emit(f"published {rec['change_id']} to {base} at {target}")
    _end_published_set(ports, team, rec["zone"])
    publication_followups.close_published_fixes(ports, team, rec["change_id"], target, rec["commit"])
    file_held_findings(ports, team, rec["zone"], row)
    file_squash_fix_forwards(ports, team, folder, rec, row)
    notify_dependents(ports, team, folder, rec, base, target)
    ask_review(ports, team, rec, base, target)
    checks_owed.file_placeless(ports, team, rec)
    if moves:
        publication_followups.queue_zone_moves(ports, team, rec["zone"], change, step)


def _end_published_set(ports: LandingPorts, team: Team, zone: str) -> None:
    """End each landing set in SETS_FILE that holds zone once every member has published (set_published, SPEC v5.5
    §17 step 8): first the open requests of the set's member zones (set_live_records with held: held ones too, not
    joined ones, none of another zone) are taken off their partners (release_set_folders, which prints a line for each
    whose release conflicts; that request keeps its partners), then the set ends (end_set), conflicts or not; the
    publish does not exit for them."""
    path = team.dir / SETS_FILE
    sets = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else {}
    for name, landing_set in sets.items():
        zones = {member["zone"] for member in landing_set["members"]}
        if zone in zones and publication_journal.set_published(ports, team, landing_set):
            folders_sets.release_set_folders(
                ports, team, name, folders_membership.set_live_records(ports, team, zones, held=True)
            )
            folders_sets.end_set(ports, team, name)


def notify_dependents(ports: LandingPorts, team: Team, folder: Path, rec: dict, base: str, target: str) -> None:
    """Tell reached zones in order, excluding the publisher. A reach failure cannot undo publication."""
    try:
        zones = reach(ports, team, folder, rec["changed"], base=rec["base"])
    except Exception as e:
        ports.emit(f"publish NOTEs not sent: {e}", file=ports.stderr())
        zones = []
    for zone in zones:
        if zone != rec["zone"]:
            team.notify(
                folders_coordinators.zone_coordinator(team, zone),
                "NOTE",
                f"{rec['change_id']} from zone/{rec['zone']} is on {base} at {target}: it changes your code or "
                f"code you call: {', '.join(rec['changed'])}",
            )
