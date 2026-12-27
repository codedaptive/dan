from __future__ import annotations

import dan.landing.folders.membership as folders_membership
import dan.landing.folders.partners as folders_partners
import dan.landing.folders.refuse_stale_partners as folders_refuse
import dan.landing.moves.publish as moves_publish
from dan.landing.folders.kept_tip import kept_tip
from dan.landing.folders.known_partners import known_partners
from dan.landing.folders.known_request import refuse_unknown_requests
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.named_live_records import named_live_records
from dan.landing.folders.names_request import names_request
from dan.landing.folders.record_outcome import record_outcome
from dan.landing.folders.release_member import release_member
from dan.landing.folders.retire_set import retire_set
from dan.landing.folders.strip_pin import strip_pin
from dan.landing.folders.unjoined_partners import unjoined_partners
from dan.landing.folders.waiting_members import waiting_members
from dan.landing.folders.zones import folder_lock_path
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ensure_zone_branch(ports: LandingPorts, team: Team, zone: str) -> str:
    bookmark = f"zone/{zone}"
    if not moves_publish.zone_branch_exists(ports, team, zone):
        with ports.history._exclusive(folder_lock_path(ports, team)):
            if not moves_publish.zone_branch_exists(ports, team, zone):
                git(ports, team.repo, "branch", bookmark, team.m.get("base", "main"))
    return bookmark


def cut_partners(ports: LandingPorts, team: Team, zone: str, wo: str, partners: list[str]) -> list[str]:
    refuse_unknown_requests(ports, team, partners)
    record_set = folders_membership.zone_set(ports, team, zone)
    waiting = waiting_members(record_set["members"]) if record_set else []
    if partners:
        zones = [word.partition("/")[0] for word in partners]
        if not member_zones(waiting).issuperset(zones):
            raise ValueError(
                f"--with {' '.join(partners)} is outside a named set: name a set "
                f"(codeteam-land {team.manifest} set NAME {zone}:WO {' '.join(f'{z}:WO' for z in zones)}, "
                f"SPEC v5.5 §17) if the changes compile only together, or cut without --with and wait for "
                f"{', '.join(zones)} to publish (SPEC v5.5 §19)"
            )
        _refuse_unnamed_request(team, record_set, zone, wo, partners, zones)
    if names_request(waiting, zone, wo):
        partners = folders_partners.set_partners(ports, team, zone, waiting, partners, joining=False)
        folders_refuse.refuse_stale_partners(ports, team, zone, wo, record_set["name"], partners)
    ensure_zone_branch(ports, team, zone)
    return partners


def _refuse_unnamed_request(team: Team, record_set: dict, zone: str, wo: str, partners: list[str], zones: list[str]):
    members = record_set["members"]
    if names_request(waiting_members(members), zone, wo):
        return
    current = next(f"{m['zone']}:{m['wo']}" for m in members if m["zone"] == zone)
    named = [f"{zone}:{wo}" if m["zone"] == zone else f"{m['zone']}:{m['wo']}" for m in members]
    raise ValueError(
        f"--with {' '.join(partners)}: {zone}:{wo} is not named in set {record_set['name']}: name it "
        f"(codeteam-land {team.manifest} set {record_set['name']} {' '.join(named)}, in place of {current}, "
        f"SPEC v5.5 §17) if the changes compile only together, or cut without --with and wait for "
        f"{', '.join(zones)} to publish (SPEC v5.5 §19)"
    )


def partner_side(ports: LandingPorts, team: Team, word: str) -> str:
    word = strip_pin(word)
    partner, slash, wo = word.partition("/")
    zone_ref = f"refs/heads/zone/{partner}"
    if not slash:
        return zone_ref
    name = folders_partners.wuji_partner(word)
    joined = member_joined(ports, team, partner, wo)

    def in_zone(ref: str) -> bool:
        return not git(ports, team.repo, "merge-base", "--is-ancestor", ref, zone_ref, check=False).returncode

    request = f"refs/heads/req/{name}"
    if not git(ports, team.repo, "rev-parse", "-q", "--verify", request, check=False).returncode and (
        not joined or in_zone(request)
    ):
        return request
    kept = kept_tip(ports, team, name)
    return kept if kept and in_zone(kept) else zone_ref


def member_zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def end_set(ports: LandingPorts, team: Team, name: str, record: dict | None = None,
            partners: dict[str, list[str]] | None = None) -> list[dict] | None:
    """Release the set's open requests and retire its record with their outcomes. Returns the records whose release
    conflicted, or None when the release was held and the set stays."""
    path = team.dir / SETS_FILE
    if record is None:
        record = read_record(ports.files, path, {}).get(name)
    kept = []
    current = None
    if record is not None:
        kept = release_set_folders(ports, team, name, named_live_records(ports, team, record["members"]), partners)
        if kept is None:
            return None
        sets = read_record(ports.files, path, {})
        current = sets.get(name)
    if current is None:
        ports.emit(f"set {name}: already ended")
    elif _identity(current) != _identity(record):
        ports.emit(f"set {name}: replaced during release, kept the new set")
    else:
        retire_set(ports, team, name, sets)
        ports.emit(f"set {name}: ended")
    return kept


def _identity(record: dict) -> tuple:
    return record.get("named"), [(member["zone"], member["wo"]) for member in record["members"]]


def release_set_folders(ports: LandingPorts, team: Team, name: str, records: list[dict],
                        partners: dict[str, list[str]] | None = None) -> list[dict] | None:
    """Take the records out of the set, saving each one's outcome in it before the next; a kept one keeps its
    partners. Returns those whose release conflicted, or None when a partner request has not joined: then nothing is
    released and each such partner is printed."""
    releasing = [(rec, known_partners(ports, team, rec, partners or {})) for rec in records]
    unjoined = [(rec["wo"], word) for rec, merges in releasing if merges
                for word in unjoined_partners(ports, team, rec, merges)]
    for wo, word in unjoined:
        ports.emit(f"set {name}: held, nothing released: {wo}'s partner {word} has not joined")
    if unjoined:
        return None
    named = read_record(ports.files, team.dir / SETS_FILE, {}).get(name, {}).get("named")
    conflicted = []
    for rec, merges in releasing:
        try:
            kept = release_member(ports, name, rec, merges) if merges else None
        except JjError as ex:
            if (getattr(ex, "answer", None) or {}).get("exit") != 3:
                raise
            ports.emit(f"set {name}: {rec['wo']} keeps its partners: its release conflicts in {rec['tree']}")
            conflicted.append(rec)
            kept = "conflict"
        record_outcome(ports, team, name, named, rec, kept)
        if kept is None:
            ports.emit(f"set {name}: {rec['wo']} taken out of the set")
    return conflicted
