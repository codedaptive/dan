from __future__ import annotations

import json

import dan.landing.landing.holds as landing_holds
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.publication.reset as publication_reset
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.landing.stop_g7 import stop_g7
from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.shared.commands import die
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_back_out(ports: LandingPorts, team: Team, a: object) -> None:
    """Back the landing in flight out (SPEC v5.5 §11, back-out on request). Each --hold is paired in order with a
    --because; a count that differs, or a blank reason, is a usage error (exit 2) before anything moves. Under the
    landing lock: with no landing record it is refused (exit 5). A G7 marker whose g7-run is dead, reused or unnamed
    counts as absent (without_dead_g7). A live G7 is refused the same way, with nothing moved or recorded, unless the
    batch is stale (the base branch's recorded position is no longer the record's "base") or untested (G7 ended with
    "result_ids" empty). Then back-out sends SIGTERM to g7-run and its children and waits up to 10 seconds.
    Survivors get SIGKILL and another 5 seconds to exit. If any remain alive, back-out exits 5 without moving
    anything, stopping anything further or recording holds. Every --hold is resolved first (hold_target):
    an unknown change, or one that is no zone's squash out, exits 5 with nothing moved,
    stopped or recorded. Integration goes back on the record's base (reset_landing, step "back-out"), which removes
    the landing record; a stale batch's integration then moves on to the base branch's recorded position
    (reset_onto), recorded under "back-out". Only after that is each hold recorded (save_hold). Approvals stand. One
    line is printed per member that left, with its change ID and the position."""
    require_v55(ports, "back-out", team)
    holds = _holds(ports, a)
    with Lock(ports, team):
        path = team.dir / LANDING_FILE
        if not is_file(path, ports=ports):
            die(ports, "back-out: no landing in flight")
        rec = json.loads(ports.files.read_text(path))
        live = without_dead_g7(ports, rec)
        stale = _stale_base(ports, team, rec)
        untested = "result_ids" in rec and not rec["result_ids"]
        if "g7_started" in live and stale is None and not untested:
            die(ports, "back-out: the landing's G7 has started")
        targets = [
            (*landing_holds.hold_target(ports, team, change, what=f"back-out --hold {change}"), because)
            for change, because in holds
        ]
        if "g7_started" in live and not stop_g7(ports, live["g7_pid"], live.get("g7_birth")):
            die(ports, f"back-out: the landing's G7 run (pid {live['g7_pid']}) did not exit after SIGTERM and SIGKILL;"
                " nothing moved")
        with jj_failures(ports, "back-out"):
            folder = landing_integration.integration_folder(ports, team)
            position = publication_reset.reset_landing(ports, team, rec, folder, step="back-out")
            if stale is not None:
                position = publication_reset.reset_onto(ports, team, folder, stale)
                record_positions(ports, team, {f"refs/heads/{team.integration}": position}, "back-out")
        for change_id, zone, because in targets:
            landing_holds.save_hold(ports, team, change_id, zone, because)
    for member in landing_membership.landing_members(rec):
        ports.emit(f"{member['change_id']}: backed out, integration at {position}")


def _stale_base(ports: LandingPorts, team: Team, rec: dict) -> str | None:
    """The base branch's recorded position when the record has a base that is no longer that position, else None."""
    refs = recorded_positions(ports, team.dir / POSITIONS_FILE) or {}
    recorded = (refs.get(f"refs/heads/{team.m.get('base', 'main')}") or "").strip()
    base = str(rec.get("base") or "").strip()
    if not recorded or not base or recorded == base:
        return None
    return recorded


def _holds(ports: LandingPorts, a: object) -> list[tuple[str, str]]:
    """The (change, reason) pairs, in the order given; exit 2 on a count that differs or a blank reason."""
    changes, reasons = a.hold or [], a.because or []
    if len(changes) != len(reasons) or not all(r.strip() for r in reasons):
        die(ports, "back-out: give each --hold <change> its own --because '<reason>'", 2)
    return [(change, because.strip()) for change, because in zip(changes, reasons)]
