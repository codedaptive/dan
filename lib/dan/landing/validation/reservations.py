from __future__ import annotations

from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.timefmt.display import clock_text


def reservation_held(ports: LandingPorts, host: str) -> dict | None:
    return ports.reservations(ports.root / "run").held(host, ports.clock.now())


def host_reserved(ports: LandingPorts, host: str, C: str) -> dict | None:
    """The live reservation of Stage 6's host (D510), said once per reservation and commit in the runner's log."""
    held = reservation_held(ports, host)
    if held and (key := (host, held.get("by"), held.get("since"), C)) not in ports.reservation_said:
        ports.reservation_said.add(key)
        until = clock_text(ports.localtime(float(held["until"])))
        ports.stdout(f"Stage 6 at {C[:10]} waits: {host} is reserved by {held.get('by')} until {until} ({held.get('reason')})",
              flush=True)
    return held


def cmd_host_reserve(ports: LandingPorts, team: Team, a) -> None:
    """Reserve a validation host for this team's timed run (D510): no team starts a new Stage 6 run there until it
    is released or its minutes run out (at most HostReservation's cap); a run already going finishes."""
    try:
        row = ports.reservations(ports.root / "run").take(a.host, a.minutes, team.manifest.stem, a.reason, ports.clock.now())
    except ValueError as ex:
        die(ports, f"host-reserve: {ex}")
    ports.stdout(f"{a.host} reserved by {row['by']} until {clock_text(ports.localtime(row['until']))}")


def cmd_host_release(ports: LandingPorts, team: Team, a) -> None:
    try:
        released = ports.reservations(ports.root / "run").release(a.host, team.manifest.stem, ports.clock.now())
    except ValueError as ex:
        die(ports, f"host-release: {ex}")
    if not released:
        die(ports, f"host-release: {a.host} is reserved by another team, not {team.manifest.stem}")
    ports.stdout(f"{a.host} released")
