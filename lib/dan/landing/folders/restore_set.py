from __future__ import annotations

from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def restore_set(ports: LandingPorts, team: Team, name: str) -> None:
    """Restore a retired set unless its name or a member zone is already in use."""
    from dan.landing.folders.sets import member_zones

    retired = team.dir / RETIRED_SETS_DIR / f"{name}.retired.json"
    record = ports.open_orders.retired_set(team, name)
    if record is None:
        return
    path = team.dir / SETS_FILE
    sets = ports.open_orders.sets(team)
    if name in sets:
        ports.emit(f"set {name}: not restored, name already live")
        return
    zones = member_zones(record["members"])
    for other, live in sets.items():
        if overlap := zones & member_zones(live["members"]):
            ports.emit(f"set {name}: not restored, zone {min(overlap)} belongs to set {other}")
            return
    sets[name] = record
    save_record(ports, path, sets)
    ports.files.remove(retired)
    ports.emit(f"set {name}: restored")
