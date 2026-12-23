import shlex
import tomllib
from pathlib import Path

from dan.landing.checks.bare_test_id import bare_test_id
from dan.landing.folders.failed_ids import failed_ids
from dan.landing.landing.roots import lane_rec
from dan.landing.queue.followups import step_owner
from dan.landing.queue.timing import is_test_step
from dan.ports.files import is_file
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _crate(ports: LandingPorts, folder: Path, command: str) -> str | None:
    try:
        directory = next((word[4:] for word in shlex.split(command) if word.startswith("DIR=")), None)
        if not directory:
            return None
        manifest = tomllib.loads(ports.files.read_text(folder / directory / "Cargo.toml"))
        name = manifest["package"]["name"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return name.replace("-", "_") if isinstance(name, str) else None


def _lane_command(ports: LandingPorts, team: Team, step: str) -> bool:
    zone = step_owner(team, step, ports=ports) if is_test_step(step) else "orc"
    return bool(lane_rec(team, zone).get("test"))


def _place(ports: LandingPorts, team: Team, folder: Path, entry: dict, row: dict, command: str) -> bool:
    if row.get("outcome") == "HUNG":
        entry["outcome"] = "HUNG"
        return True
    ids = failed_ids(ports, folder, [row])
    if not ids:
        if is_test_step(entry["step"]):
            entry["unplaced"] = []
            return False
        return True
    on_file = all(is_file(ports.files, folder / bare_test_id(test).partition("::")[0]) for test in ids)
    if not on_file and not _lane_command(ports, team, entry["step"]):
        crate = _crate(ports, folder, command)
        if not crate:
            entry["unplaced"] = ids
            return False
        entry["crate"] = crate
        ports.emit(f"G7 {entry['step']}: {', '.join(ids)} placed in crate {crate}")
    entry["tests"] = ids
    return True


def placed_ids(ports: LandingPorts, team: Team, folder: Path, rec: dict) -> list[dict]:
    """Enrich whole-step failures in place and return only entries comparable on the base."""
    rows = {row["step"]: row for row in rec.get("g7_result", {}).get("steps", [])}
    commands = {step["step"]: step["command"] for step in rec["g7"]}
    comparable = []
    for entry in rec["g7_failures"]:
        step = entry["step"]
        if entry["tests"] or entry["check"] is not None or step not in rows:
            comparable.append(entry)
        elif _place(ports, team, folder, entry, rows[step], commands[step]):
            comparable.append(entry)
    return comparable
