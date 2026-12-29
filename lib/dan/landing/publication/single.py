from __future__ import annotations

from pathlib import Path

import dan.landing.approval.storage as approval_storage
import dan.landing.checks.owed as checks_owed
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.sets as folders_sets
import dan.landing.publication.followups as publication_followups
import dan.landing.publication.journal as publication_journal
import dan.landing.publication.reset as publication_reset
import dan.landing.publication.rows as publication_rows
from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.documents.queue import queue_docs_job
from dan.landing.features.record_landed import record_landed
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
    SETS_FILE,
)
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.publication import gate
from dan.landing.publication.die_if_checked_out import die_if_checked_out
from dan.landing.publication.heads_publish import publish_heads
from dan.landing.reach.dependencies import reach
from dan.landing.review.publications import ask_review
from dan.landing.shared.commands import GATE, die
from dan.landing.shared.findings import file_held_findings
from dan.landing.shared.records import read_record
from dan.landing.validation.checkout import move_live_checkout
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
    heads: bool = True,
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
            recheck=recheck,
            passed=g7_passed,
            comments=comments_only,
            no_new_failure=no_new_failure,
        )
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
        die_if_checked_out(ports, refused)
        publication_reset.reset_landing(ports, team, rec, folder, origin=refused.position, step=step)
        checks_owed.file_placeless(ports, team, rec)
        die(
            ports,
            f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
            f"the moved {base} (accept-positions), land it again: land-change {rec['change_id']}",
            GATE,
        )
    record_positions(ports, team, {base_ref: target}, "publish")
    if target != expected:
        move_live_checkout(ports, team, expected, target)
        publication_journal.pack_refs(ports, team)
    approval_storage.mark_approval_published(ports, team, rec["zone"], rec["commit"])
    record_landed(ports, team, rec["change_id"], target)
    row = publication_rows.published_row(ports, rec, target, folder)
    publication_journal.append_published_row(ports, team, row)
    queue_docs_job(ports, team, rec, target, row, folder)
    checks_owed.off_path_fix_forward(ports, team, rec, [], owe_only=True)
    ports.files.remove(team.dir / LANDING_FILE)
    ports.emit(f"published {rec['change_id']} to {base} at {target}")
    heads = publish_heads(ports, team, target) if heads else 0
    _end_published_set(ports, team, rec["zone"])
    publication_followups.close_published_fixes(ports, team, rec["change_id"], target, rec["commit"])
    file_held_findings(ports, team, rec["zone"], row)
    file_squash_fix_forwards(ports, team, folder, rec, row)
    notify_dependents(ports, team, folder, rec, base, target)
    ask_review(ports, team, rec, base, target)
    checks_owed.file_placeless(ports, team, rec)
    if moves:
        publication_followups.queue_zone_moves(ports, team, rec["zone"], change, step)
    if heads:
        raise SystemExit(heads)


def _end_published_set(ports: LandingPorts, team: Team, zone: str) -> None:
    """End each landing set in SETS_FILE that holds zone once every member has published (set_published, SPEC v5.5
    §17 step 8): first the open requests of the set's member zones (set_live_records with held: held ones too, not
    joined ones, none of another zone) are taken off their partners (release_set_folders, which prints a line for each
    whose release conflicts; that request keeps its partners), then the set ends (end_set), conflicts or not; the
    publish does not exit for them."""
    sets = read_record(ports.files, team.dir / SETS_FILE, {})
    for name, landing_set in sets.items():
        zones = folders_sets.member_zones(landing_set["members"])
        if zone in zones and publication_journal.set_published(ports, team, landing_set):
            folders_sets.end_set(ports, team, name, landing_set)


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
