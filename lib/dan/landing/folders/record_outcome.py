from __future__ import annotations

from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import read_record, save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_outcome(ports: LandingPorts, team: Team, name: str, named: str | None, rec: dict,
                   kept: str | None) -> None:
    """Mark the request in its live set as kept for the given reason or, with None, released; then take a released
    request's own record off the set. A set ended or named again since `named` is not marked."""
    path = team.dir / SETS_FILE
    sets = read_record(ports.files, path, {})
    if name in sets and sets[name].get("named") == named:
        for member in sets[name]["members"]:
            if (member["zone"], member["wo"]) == (rec["zone"], rec["wo"]):
                member.pop("reason", None)
                member.update({"outcome": "kept", "reason": kept} if kept else {"outcome": "released"})
        save_record(ports, path, sets)
    if kept:
        return
    for key in ("partners", "v55_set", "merge_parents"):
        rec.pop(key, None)
    team.save_wo(rec)
