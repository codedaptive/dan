# cmd_host_reserve: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
from dan.timefmt.display import clock_text


def cmd_host_reserve(team: Team, a) -> None:
    """Reserve a validation host for this team's timed run (D510): no team starts a new Stage 6 run there until it
    is released or its minutes run out (at most HostReservation's cap); a run already going finishes."""
    try:
        row = HostReservation(HERE.parent / "run").take(a.host, a.minutes, team.manifest.stem, a.reason, time.time())
    except ValueError as ex:
        die(f"host-reserve: {ex}")
    print(f"{a.host} reserved by {row['by']} until {clock_text(time.localtime(row['until']))}")
