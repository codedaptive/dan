from __future__ import annotations

import json

import dan.landing.landing.holds as landing_holds
import dan.landing.landing.integration as landing_integration
import dan.landing.landing.membership as landing_membership
import dan.landing.publication.reset as publication_reset
from dan.landing.folders.guards import jj_failures, require_landing
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.landing.workspace import Lock
from dan.landing.shared.commands import die
from dan.landing.shared.without_dead_g7 import without_dead_g7
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def cmd_back_out(ports: LandingPorts, team: Team, a: object) -> None:
    """Back the landing in flight out (SPEC v5.5 §11, "On request, after a G6 split"). Each --hold is paired in order
    with a --because; a count that differs, or a blank reason, is a usage error (exit 2) before anything moves. Under
    the landing lock: no landing record or a live combined-tests-run marker means refusal (exit 5) with nothing moved or recorded.
    A dead or pid-less marker counts as absent. Then every --hold is resolved (hold_target): an unknown
    change, or one that is no zone's squash out, exits 5 with nothing moved or recorded. Integration then goes back on
    the record's base (reset_landing, step "back-out"), which removes the landing record and records the position; only
    after it returns is each hold recorded as land-hold records it (save_hold, released by
    `land-hold <change> --release`), so a reset that fails records no hold. Approvals are not touched. One line is
    printed per member that left, with its change ID and the position."""
    require_landing(ports, "back-out", team)
    holds = _holds(ports, a)
    with Lock(ports, team):
        path = team.dir / LANDING_FILE
        if not is_file(path, ports=ports):
            die(ports, "back-out: no landing in flight")
        rec = without_dead_g7(ports, json.loads(ports.files.read_text(path)))
        if "g7_started" in rec:
            die(ports, "back-out: the landing's combined integration tests have started")
        targets = [
            (*landing_holds.hold_target(ports, team, change, what=f"back-out --hold {change}"), because)
            for change, because in holds
        ]
        with jj_failures(ports, "back-out"):
            position = publication_reset.reset_landing(
                ports, team, rec, landing_integration.integration_folder(ports, team), step="back-out"
            )
        for change_id, zone, because in targets:
            landing_holds.save_hold(ports, team, change_id, zone, because)
    for member in landing_membership.landing_members(rec):
        ports.emit(f"{member['change_id']}: backed out, integration at {position}")


def _holds(ports: LandingPorts, a: object) -> list[tuple[str, str]]:
    """The (change, reason) pairs, in the order given; exit 2 on a count that differs or a blank reason."""
    changes, reasons = a.hold or [], a.because or []
    if len(changes) != len(reasons) or not all(r.strip() for r in reasons):
        die(ports, "back-out: give each --hold <change> its own --because '<reason>'", 2)
    return [(change, because.strip()) for change, because in zip(changes, reasons)]
