from __future__ import annotations

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.folders.sets as folders_sets
from dan.landing.folders.guards import require_v55
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import CONFLICT, die, now
from dan.landing.shared.records import read_record, save_record
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_set(ports: LandingPorts, team, a):
    require_v55(ports, "set", team)
    if a.end:
        if a.members:
            die(ports, f"set {a.name} --end takes no members", CONFLICT)
        try:
            kept = folders_sets.end_set(ports, team, a.name)
        except JjError:
            record = read_record(ports.files, team.dir / SETS_FILE, {}).get(a.name, {})
            zones = folders_sets.member_zones(record.get("members", []))
            held = "\n".join(
                f"{rec['wo']} {rec['tree']}"
                for rec in folders_membership.set_live_records(ports, team, zones, held=True)
                if folders_membership.request_partners(ports, team, rec["zone"], rec["wo"])
            )
            die(ports, f"set {a.name}: release refused; still on partners:\n{held}")
        else:
            _exit_on_kept(ports, a.name, kept)
        return
    path = team.dir / SETS_FILE
    sets = read_record(ports.files, path, {})
    members = [_member(ports, arg) for arg in a.members]
    _check_zones(ports, team, a.name, [member["zone"] for member in members], sets)
    previous = sets.get(a.name, {}).get("members", [])
    departed = folders_sets.member_zones(previous) - folders_sets.member_zones(members)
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
        taken = sorted(set(zones) & folders_sets.member_zones(record["members"]))
        if other != name and taken:
            die(ports, f"set {name}: {', '.join(taken)} already in set {other}; end it first", CONFLICT)
