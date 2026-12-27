import sys

from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.pinned_zit_row import pinned_zit_row
from dan.landing.folders.validation import zone_run_tip
from dan.landing.folders.zone_push import zone_push
from dan.landing.shared.commands import GATE
from dan.ports.landing import LandingPorts


def cmd_zone_push(ports: LandingPorts, team, a) -> None:
    """Push the zone's tip and close its joined requests while the tip's ZIT pass stands. It runs no test.
    Exit 3: no standing pass, else zone_push's exits."""
    require_v55(ports, "zone-push", team)
    with jj_failures(ports, f"zone-push {a.zone}"):
        tip = zone_run_tip(ports, team.repo, a.zone)
    row = pinned_zit_row(ports, team, a.zone, tip)
    if row is None:
        ports.emit(f"zone-push {a.zone}: REFUSED: no standing zit pass on {tip}")
        sys.exit(GATE)
    if code := zone_push(ports, team, a.zone, row, tip):
        sys.exit(code)
