from __future__ import annotations

from pathlib import Path

import dan.landing.folders.membership as folders_membership
import dan.landing.folders.partners as folders_partners
import dan.landing.moves.publish as moves_publish
from dan.landing.folders.kept_tip import kept_tip
from dan.landing.folders.known_request import refuse_unknown_requests
from dan.landing.folders.names_request import names_request
from dan.landing.folders.retirement import gone_workspace
from dan.landing.folders.zones import folder_lock_path
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record, save_record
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
    ensure_zone_branch(ports, team, zone)
    record_set = folders_membership.zone_set(ports, team, zone)
    if record_set and names_request(record_set["members"], zone, wo):
        partners = folders_partners.set_partners(ports, team, zone, record_set["members"], partners, joining=False)
    return partners


def partner_side(ports: LandingPorts, team: Team, word: str) -> str:
    partner, slash, _ = word.partition("/")
    if slash:
        name = folders_partners.wuji_partner(word)
        request = f"refs/heads/req/{name}"
        if not git(ports, team.repo, "rev-parse", "-q", "--verify", request, check=False).returncode:
            return request
        if kept := kept_tip(ports, team, name):
            return kept
    return f"refs/heads/zone/{partner}"


def member_zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def end_set(ports: LandingPorts, team: Team, name: str, record: dict | None = None) -> list[dict]:
    path = team.dir / SETS_FILE
    if record is None:
        record = read_record(ports.files, path, {}).get(name)
    kept = []
    current = None
    if record is not None:
        records = folders_membership.set_live_records(ports, team, member_zones(record["members"]), held=True)
        kept = release_set_folders(ports, team, name, records)
        sets = read_record(ports.files, path, {})
        current = sets.get(name)
    if current is None:
        ports.emit(f"set {name}: already ended")
    elif any(current.get(key) != record.get(key) for key in ("named", "members")):
        ports.emit(f"set {name}: replaced during release, kept the new set")
    else:
        del sets[name]
        save_record(ports, path, sets)
        ports.emit(f"set {name}: ended")
    return kept


def release_set_folders(ports: LandingPorts, team: Team, name: str, records: list[dict]) -> list[dict]:
    conflicted = []
    for rec in records:
        if not folders_membership.request_partners(ports, team, rec["zone"], rec["wo"]):
            continue
        tree = rec["tree"]
        try:
            if gone_workspace(ports, Path(tree)):
                ports.emit(f"set {name}: {rec['wo']} not released: {tree} is not a git work tree")
            elif ports.files.is_dir(Path(tree)):
                ports.history.release_folder(tree)
                if base := folders_partners.wuji_base(ports, tree):
                    rec["base"] = rec["zone_boundary"] = base
        except JjError as ex:
            if (getattr(ex, "answer", None) or {}).get("exit") != 3:
                raise
            ports.emit(f"set {name}: {rec['wo']} keeps its partners: its release conflicts in {rec['tree']}")
            conflicted.append(rec)
            continue
        for key in ("partners", "v55_set", "merge_parents"):
            rec.pop(key, None)
        team.save_wo(rec)
        ports.emit(f"set {name}: {rec['wo']} taken out of the set")
    return conflicted
