import json

from dan.landing.recheck.journal import read_recheck
from dan.landing.shared.commands import NOT_MOVED, git
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def v54_unmoved(ports: LandingPorts, team: Team) -> bool:
    return (
        not team.lab
        and git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False).returncode
        != 0
    )


def runner_unmoved(ports: LandingPorts, team: Team, command: str) -> bool:
    # A [land] v55 team has no landing branch, so the v5.4 move check does not apply to its runners.
    if team.v55 or not v54_unmoved(ports, team):
        return False
    path = team.dir / f"{command}-not-moved.json"
    printed = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else None
    stamp = ports.clock.now()
    # Persist per runner so a process restart does not repeat the hourly log line.
    if printed is None or stamp - printed["time"] >= 3600:
        ports.emit(NOT_MOVED, file=ports.stderr(), flush=True)
        save_record(ports, path, {"time": stamp})
    return True


def move_tip(ports: LandingPorts, team: Team) -> str | None:
    if team.lab:
        return None
    path = team.dir / "v54-move.json"
    if ports.files.exists(path):
        return json.loads(ports.files.read_text(path))["old_integration"]
    return next((row["M"] for row in read_recheck(team, ports=ports) if row.get("move") is True), None)


def stage_rows(team: Team, rows: list[dict], T: str | None) -> list[dict]:
    return rows if T is None else [row for row in rows if row.get("v54") is True]
