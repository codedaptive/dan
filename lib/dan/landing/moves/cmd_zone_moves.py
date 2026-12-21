from argparse import Namespace
from contextlib import ExitStack

from dan.landing.folders.coordinators import v55_zones, zone_coordinator
from dan.landing.folders.guards import require_v55
from dan.landing.moves.advance import move_zones_onto
from dan.landing.moves.locks import moves_run_lock
from dan.landing.shared.commands import GATE, die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_zone_moves(ports: LandingPorts, team: Team, a: Namespace) -> None:
    """Move zones after a hotfix without the landing lock (SPEC v5.5 §9 and §22 step 1)."""
    session = ports.session
    if not session or session not in ("creator", "orc", zone_coordinator(team, "orc")):
        die(ports, "zone-moves: only creator, orc or the orchestrator may run this command", 5)
    require_v55(ports, "zone-moves", team)
    try:
        with ExitStack() as stack:
            try:
                stack.enter_context(moves_run_lock(ports, team, wait=False))
            except BlockingIOError:
                die(
                    ports,
                    "zone-moves: a run of moves is going (a publish's or a queue-run pass's); "
                    "nothing moved; run zone-moves again when it ends",
                    GATE,
                )
            decisions = move_zones_onto(ports, team, team.m.get("base", "main"), v55_zones(team), published=None)
    except (JjError, ValueError, OSError) as e:
        die(ports, f"zone-moves: {e}", 1)
    for zone, decision in sorted(decisions.items()):
        ports.output(f"zone-moves: zone/{zone}: {decision}")
