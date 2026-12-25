from __future__ import annotations

from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def retire_set(ports: LandingPorts, team: Team, name: str, sets: dict) -> None:
    """Move the named set's record out of sets, the live records just read, to its retired file."""
    folder = team.dir / RETIRED_SETS_DIR
    ports.files.ensure_folder(folder)
    save_record(ports, folder / f"{name}.retired.json", sets[name])
    save_record(ports, team.dir / SETS_FILE, {other: record for other, record in sets.items() if other != name})
