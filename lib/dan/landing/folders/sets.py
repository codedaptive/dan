from __future__ import annotations

from pathlib import Path

import dan.landing.folders.membership as folders_membership
import dan.landing.folders.partners as folders_partners
import dan.landing.moves.publish as moves_publish
from dan.landing.folders.zones import folder_lock_path
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import GATE, die, git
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
    ensure_zone_branch(ports, team, zone)
    if record_set := folders_membership.zone_set(ports, team, zone):
        partners = folders_partners.set_partners(ports, team, zone, record_set["members"], partners, joining=False)
    for word in partners:
        if commits := folders_partners.own_zone_work(ports, team, zone, word):
            die(
                ports,
                f"partner {word} contains unjoined work of {zone}: {', '.join(commits[:3])}; "
                "cut without that partner or once that work has joined",
                GATE,
            )
    # Whether the partners merge is ccwuji's answer (folder request --with): it settles receipts and configured
    # table unions, and refuses a real conflict naming the partner and files. A raw git merge here refused what
    # ccwuji merges (aimodel #37236, #37305).
    return partners


def partner_side(ports: LandingPorts, team: Team, word: str) -> str:
    partner, slash, _ = word.partition("/")
    if slash:
        request = f"refs/heads/req/{folders_partners.wuji_partner(word)}"
        if not git(ports, team.repo, "rev-parse", "-q", "--verify", request, check=False).returncode:
            return request
    return f"refs/heads/zone/{partner}"


def member_zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def end_set(ports: LandingPorts, team: Team, name: str, record: dict | None = None) -> list[dict]:
    """Release live requests, then remove only this set. A publish and --end can finish the same set."""
    path = team.dir / SETS_FILE
    if record is None:
        record = read_record(ports.files, path, {}).get(name)
    kept = []
    current = None
    if record is not None:
        records = folders_membership.set_live_records(ports, team, member_zones(record["members"]), held=True)
        kept = release_set_folders(ports, team, name, records)
        # Publication can finish the set while the folders are being released.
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
    """Take the request records that have partners (request_partners, their cut's --with) off them when their zone
    leaves the landing set NAME (cmd_set), held records too (SPEC v5.5 §17 step 8). Each such folder is released
    (codeteam_jj.release_folder); released, or not on its partners, the record loses partners,
    partner_advisories, v55_set and merge_parents and is saved, with one line. A released folder's base and
    zone_boundary follow its new Wuji base when available. A record whose folder is gone has nothing to release: it only
    loses those keys. A release ccwuji refuses with exit 3 (it conflicts) leaves the record as it is, its folder on its
    partners, named on one line; any other refusal raises. A record with no partners is not touched. Returns the
    records whose release conflicted."""
    conflicted = []
    for rec in records:
        if not folders_membership.request_partners(ports, team, rec["zone"], rec["wo"]):
            continue
        try:
            if ports.files.is_dir(Path(rec["tree"])):
                ports.history.release_folder(rec["tree"])
                if base := folders_partners.wuji_base(ports, rec["tree"]):
                    rec["base"] = rec["zone_boundary"] = base
        except JjError as ex:
            if (getattr(ex, "answer", None) or {}).get("exit") != 3:
                raise
            ports.emit(f"set {name}: {rec['wo']} keeps its partners: its release conflicts in {rec['tree']}")
            conflicted.append(rec)
            continue
        for key in ("partners", "partner_advisories", "v55_set", "merge_parents"):
            rec.pop(key, None)
        team.save_wo(rec)
        ports.emit(f"set {name}: {rec['wo']} taken out of the set")
    return conflicted
