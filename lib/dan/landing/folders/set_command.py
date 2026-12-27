from __future__ import annotations

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.sets as folders_sets
from dan.landing.folders.guards import require_v55
from dan.landing.folders.known_partners import known_partners
from dan.landing.folders.known_request import refuse_unknown_requests
from dan.landing.folders.live_leads import refuse_live_leads
from dan.landing.folders.named_live_records import named_live_records
from dan.landing.folders.set_lock import set_lock
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import CONFLICT, GATE, die, now
from dan.landing.shared.records import read_record, save_record
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_set(ports: LandingPorts, team, a):
    require_v55(ports, "set", team)
    if a.end:
        if a.members:
            die(ports, f"set {a.name} --end takes no members", CONFLICT)
        with set_lock(ports, team, a.name):
            return _end(ports, team, a.name)
    path = team.dir / SETS_FILE
    with set_lock(ports, team, a.name):
        sets = read_record(ports.files, path, {})
        members = [_member(ports, arg) for arg in a.members]
        _check_zones(ports, team, a.name, [member["zone"] for member in members], sets)
        refuse_unknown_requests(ports, team, [f"{m['zone']}/{m['wo']}" for m in members])
        previous = sets.get(a.name, {}).get("members", [])
        departed = folders_sets.member_zones(previous) - folders_sets.member_zones(members)
        released = named_live_records(ports, team, [m for m in previous if m["zone"] in departed])
        partners = refuse_live_leads(ports, team, a.name, released)
        kept = folders_sets.release_set_folders(ports, team, a.name, released, partners)
        if kept is None:
            raise SystemExit(GATE)
        sets[a.name] = {"members": members, "named": now(ports), "g4": {}}
        save_record(ports, path, sets)
    ports.emit(f"set {a.name}: {' '.join(a.members)}")
    _exit_on_kept(ports, a.name, kept)


def _end(ports: LandingPorts, team: Team, name: str) -> None:
    record = read_record(ports.files, team.dir / SETS_FILE, {}).get(name)
    partners = (None if record is None
                else refuse_live_leads(ports, team, name, named_live_records(ports, team, record.get("members", []))))
    try:
        kept = folders_sets.end_set(ports, team, name, partners=partners)
    except JjError:
        held = "\n".join(
            f"{rec['wo']} {rec['tree']}"
            for rec in named_live_records(ports, team, (record or {}).get("members", []))
            if known_partners(ports, team, rec, partners or {})
            and {"partners", "v55_set", "merge_parents"} & rec.keys()
        )
        die(ports, f"set {name}: release refused; still on partners:\n{held}")
    else:
        if kept is None:
            raise SystemExit(GATE)
        _exit_on_kept(ports, name, kept)


def _exit_on_kept(ports: LandingPorts, name: str, kept: list[dict]) -> None:
    """Exit 3 naming the requests whose release from their partners conflicted, if any."""
    if kept:
        die(
            ports,
            f"set {name}: {', '.join(rec['wo'] for rec in kept)} keep their partners: "
            "their release conflicts; resolve it in their folders",
            3,
        )


def _member(ports: LandingPorts, arg: str) -> dict:
    """One ZONE:WO argument as {"zone", "wo"}."""
    zone, _, wo = arg.partition(":")
    if not zone or not wo:
        die(ports, f"set: {arg!r} is not ZONE:WO", CONFLICT)
    return {"zone": zone, "wo": wo}


def _check_zones(ports: LandingPorts, team: Team, name: str, zones: list[str], sets: dict) -> None:
    """Die unless the zones are at least two, distinct, the team's v5.5 zones, and in no set but this one (exit 2)."""
    if len(zones) < 2:
        die(ports, f"set {name}: a set needs at least two members, as ZONE:WO", CONFLICT)
    if len(set(zones)) < len(zones):
        die(ports, f"set {name}: each member must be a different zone", CONFLICT)
    unknown = [zone for zone in zones if zone not in folders_coordinators.v55_zones(team)]
    if unknown:
        die(ports, f"set {name}: not a zone of this team: {', '.join(unknown)}", CONFLICT)
    for other, record in sets.items():
        taken = sorted(set(zones) & folders_sets.member_zones(record["members"]))
        if other != name and taken:
            die(ports, f"set {name}: {', '.join(taken)} already in set {other}; end it first", CONFLICT)
