from __future__ import annotations

import dan.landing.moves.publish as moves_publish
from dan.landing.folders.retire_set import retire_set
from dan.landing.folders.zones import folder_lock_path
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ensure_zone_branch(ports: LandingPorts, team: Team, zone: str) -> str:
    bookmark = f"zone/{zone}"
    if not moves_publish.zone_branch_exists(ports, team, zone):
        with ports.history._exclusive(folder_lock_path(ports, team)):
            if not moves_publish.zone_branch_exists(ports, team, zone):
                git(ports, team.repo, "branch", bookmark, team.m.get("base", "main"))
    return bookmark


def member_zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def end_set(ports: LandingPorts, team: Team, name: str) -> None:
    """Retire a landed set's record; no request folder is touched."""
    sets = read_record(ports.files, team.dir / SETS_FILE, {})
    if name not in sets:
        ports.emit(f"set {name}: already ended")
        return
    retire_set(ports, team, name, sets)
    ports.emit(f"set {name}: ended")
