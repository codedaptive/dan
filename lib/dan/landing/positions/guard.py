from __future__ import annotations

from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
    STOPPED_FILE,
)
from dan.landing.positions.accept import accepted_publications
from dan.landing.shared.commands import die, git, now
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def v55_refs(team: Team) -> list[str]:
    """The refs the v5.5 guard checks: integration and base (one ref when they name the same branch, as on a lab team
    by default; a lab's [land] integration can name another branch)."""
    return list(dict.fromkeys([f"refs/heads/{team.integration}", f"refs/heads/{team.m.get('base', 'main')}"]))


def current_positions(ports: LandingPorts, team: Team) -> dict[str, str]:
    """Each guarded ref's full sha now; a missing ref reads as the empty string."""
    return {
        ref: git(ports, team.repo, "rev-parse", "-q", "--verify", ref, check=False).stdout.strip()
        for ref in v55_refs(team)
    }


def recorded_positions(ports: LandingPorts, path: Path) -> dict[str, str] | None:
    """The record's refs, or None when the file is missing, unreadable or not shaped {"refs": {ref: sha}}."""
    record = read_json(ports.files, path)
    refs = record.get("refs") if isinstance(record, dict) else None
    if isinstance(refs, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in refs.items()):
        return refs
    return None


def record_positions(ports: LandingPorts, team: Team, moved: dict[str, str], by: str) -> None:
    """Record where this tool just put guarded refs. A missing record starts from every guarded ref's current
    position, then takes the moved ones. An unreadable or wrongly shaped record is left as it is, so the next landing
    check stops the queue rather than this move absorbing the other ref's position. That case and a failed write
    (OSError) are reported on stderr, not raised."""
    if not team.v55:
        return
    guarded = v55_refs(team)
    moved = {ref: sha for ref, sha in moved.items() if ref in guarded}
    if not moved:
        return
    path = team.dir / POSITIONS_FILE
    refs = recorded_positions(ports, path)
    if refs is None and ports.files.exists(path):
        ports.error(
            f"v55 positions not recorded after {by}: {path} is unreadable; the next landing check stops the queue"
        )
        return
    try:
        save_record(ports,
            path,
            {"refs": (current_positions(ports, team) if refs is None else refs) | moved, "time": now(ports), "by": by},
        )
    except OSError as e:
        ports.error(f"v55 positions not recorded after {by}: {e}; the next landing check stops the queue")


def positions_hold(ports: LandingPorts, team: Team) -> bool:
    """True when integration or base is not where this tool last put it: the queue stops and lands nothing. The
    orchestrator is told once per stop; putting the refs back or accept-positions (which also writes the publication
    rows of landings base reached) clears it."""
    if not team.v55:
        return False
    path, stopped = team.dir / POSITIONS_FILE, team.dir / STOPPED_FILE
    current = current_positions(ports, team)
    if not ports.files.exists(path):
        save_record(ports, path, {"refs": current, "time": now(ports), "by": "queue-run first run"})
        return False
    # Unreadable or wrongly shaped: a mismatch, so the queue stops and accept-positions rewrites it.
    recorded = recorded_positions(ports, path) or {}
    if all(sha == recorded.get(ref) for ref, sha in current.items()):
        ports.files.remove(stopped, missing_ok=True)
        return False
    if ports.files.exists(stopped):
        return True
    moves = "; ".join(
        f"{ref} is at {sha or 'nothing'}, recorded {recorded.get(ref) or 'nothing'}" for ref, sha in current.items()
    )
    team.notify(
        team.c("orchestrator", "orc"),
        "REQUEST",
        f"v55 guard: {moves}. A ref moved outside codeteam-land, so the landing queue is stopped and lands "
        f"nothing until the refs are back at their recorded positions or the orchestrator runs "
        f"`codeteam-land {team.manifest} accept-positions`.",
    )
    save_record(ports, stopped, {"time": now(ports), "current": current, "recorded": recorded})
    ports.error(f"v55 guard: landing queue stopped: {moves}")
    return True


def cmd_accept_positions(ports: LandingPorts, team, a):
    """Record integration's and base's current tips as the guarded positions, under the landing lock. Before it
    saves them, each landed squash base reached since its recorded position gets its PUBLISHED_FILE row and its
    findings closed. accepted_publications also ends the landing sets those publications complete. Close the
    landing waiting in LANDING_FILE once every member has a published row. After saving the positions, remove
    the stop record and print each ref with its sha."""
    from dan.landing.checks.owed import close_landing
    from dan.landing.landing.membership import landing_members
    from dan.landing.landing.workspace import Lock
    from dan.landing.review.publications import published_rows

    if not team.v55:
        die(ports, "[land] v55 is off: there are no guarded positions to accept")
    with Lock(ports, team):
        current = current_positions(ports, team)
        accepted_publications(ports, team, recorded_positions(ports, team.dir / POSITIONS_FILE), current)
        waiting = read_record(ports.files, team.dir / LANDING_FILE, None)
        if waiting is not None:
            published = {row["change_id"] for row in published_rows(ports, team)}
            if all(member["change_id"] in published for member in landing_members(waiting)):
                close_landing(ports, team, waiting)
        save_record(ports, team.dir / POSITIONS_FILE, {"refs": current, "time": now(ports), "by": "accept-positions"})
        ports.files.remove(team.dir / STOPPED_FILE, missing_ok=True)
    for ref, sha in current.items():
        ports.output(f"{ref} {sha or '(missing)'}")
