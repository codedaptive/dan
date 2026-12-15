from __future__ import annotations

import json

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.folders.sets as folders_sets
from dan.landing.folders.guards import require_v55
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import CONFLICT, die, now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_set(ports: LandingPorts, team, a):
    """Name a landing set, whose members' changes compile only together (SPEC v5.5 §17 step 1), in SETS_FILE:
    {NAME: {"members": [{"zone", "wo"}, ...] in landing order, "named": <time>, "squashed": {zone: change_id}, "g4":
    {}}}, where "squashed" holds each member zone's last squash at naming (its S-2 record, out or already in base;
    a zone with none is left out); naming NAME again replaces it, and --end ends it (end_set). At least two members,
    as ZONE:WO, in distinct v5.5 zones, each in no other set, since a zone is in one set at a time; exit 2 (CONFLICT)
    otherwise, SETS_FILE untouched. Naming moves
    no folder: a member's request gets its partners at its cut (wo-cut --with). --end takes no members and exits 2 for
    a set SETS_FILE does not name. Ending the set, or naming it again without some of its zones, takes those zones'
    live request records off their partners, held ones too, before SETS_FILE changes (release_set_folders); when a
    release conflicts, that request keeps its partners, the set is still ended or named, and the command exits 3
    naming the requests (§17 step 8)."""
    require_v55(ports, "set", team)
    path = team.dir / SETS_FILE
    sets = json.loads(ports.files.read_text(path)) if ports.files.exists(path) else {}
    if a.end:
        if a.members:
            die(ports, f"set {a.name} --end takes no members", CONFLICT)
        if a.name not in sets:
            die(ports, f"set {a.name}: no such set", CONFLICT)
        kept = folders_sets.release_set_folders(
            ports,
            team,
            a.name,
            folders_membership.set_live_records(ports, team, _zones(sets[a.name]["members"]), held=True),
        )
        folders_sets.end_set(ports, team, a.name)
        _exit_on_kept(ports, a.name, kept)
        return
    members = [_member(ports, arg) for arg in a.members]
    _check_zones(ports, team, a.name, [member["zone"] for member in members], sets)
    departed = _zones(sets[a.name]["members"]) - _zones(members) if a.name in sets else set()
    kept = folders_sets.release_set_folders(
        ports, team, a.name, folders_membership.set_live_records(ports, team, departed, held=True)
    )
    sets[a.name] = {"members": members, "named": now(ports), "squashed": _squashed(ports, team, members), "g4": {}}
    save_record(ports, path, sets)
    ports.emit(f"set {a.name}: {' '.join(a.members)}")
    _exit_on_kept(ports, a.name, kept)


def _exit_on_kept(ports: LandingPorts, name: str, kept: list[dict]) -> None:
    """Exit 3 naming the requests whose release from their partners conflicted, if any."""
    if kept:
        die(
            ports,
            f"set {name}: {', '.join(rec['wo'] for rec in kept)} keep their partners: "
            "their release conflicts; resolve it in their folders",
            3,
        )


def _zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def _squashed(ports: LandingPorts, team: Team, members: list[dict]) -> dict[str, str]:
    """{zone: change_id} of each member zone whose S-2 squash record names a change: the zone's last squash, whether
    still out or already in base (squash_out answers None once a batch has moved base). A withdrawn squash clears its
    S-2 record, so its zone has no entry here."""
    recorded = {
        member["zone"]: ports.history.squash_recorded(team.repo, f"zone/{member['zone']}") for member in members
    }
    return {zone: change for zone, change in recorded.items() if change}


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
        taken = sorted(set(zones) & {member["zone"] for member in record["members"]})
        if other != name and taken:
            die(ports, f"set {name}: {', '.join(taken)} already in set {other}; end it first", CONFLICT)
