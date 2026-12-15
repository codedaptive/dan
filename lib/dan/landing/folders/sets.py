from __future__ import annotations

import json
from pathlib import Path

import dan.landing.folders.membership as folders_membership
import dan.landing.folders.partners as folders_partners
import dan.landing.moves.publish as moves_publish
from dan.landing.folders.zones import folder_lock_path
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.commands import GATE, die, git, out
from dan.landing.shared.records import save_record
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
    bookmark = ensure_zone_branch(ports, team, zone)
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
    if conflict := partner_merge_conflicts(ports, team, bookmark, partners):
        word, files = conflict
        die(ports, f"wo-cut {wo}: partner {word} conflicts in {', '.join(files)}", GATE)
    return partners


def partner_side(ports: LandingPorts, team: Team, word: str) -> str:
    partner, slash, _ = word.partition("/")
    if slash:
        request = f"refs/heads/req/{folders_partners.wuji_partner(word)}"
        if not git(ports, team.repo, "rev-parse", "-q", "--verify", request, check=False).returncode:
            return request
    return f"refs/heads/zone/{partner}"


def partner_merge_conflicts(
    ports: LandingPorts, team: Team, bookmark: str, partners: list[str]
) -> tuple[str, list[str]] | None:
    previous = f"refs/heads/{bookmark}"
    for index, word in enumerate(partners, 1):
        side = partner_side(ports, team, word)
        merge = git(
            ports, team.repo, "merge-tree", "--write-tree", "--name-only", "--no-messages", previous, side, check=False
        )
        if merge.returncode == 1:
            return word, merge.stdout.splitlines()[1:]
        if merge.returncode:
            die(ports, f"cannot check merge with partner {word}: {merge.stderr.strip()}", 1)
        if index < len(partners):
            previous = out(
                ports,
                team.repo,
                "commit-tree",
                merge.stdout.strip(),
                "-p",
                previous,
                "-p",
                side,
                "-m",
                f"Check merge with {word}",
            )
    return None


def end_set(ports: LandingPorts, team: Team, name: str) -> None:
    """End the landing set NAME: remove its entry from SETS_FILE and print `set NAME: ended`. The caller has checked
    that the set exists."""
    path = team.dir / SETS_FILE
    sets = json.loads(ports.files.read_text(path))
    del sets[name]
    save_record(ports, path, sets)
    ports.emit(f"set {name}: ended")


def release_set_folders(ports: LandingPorts, team: Team, name: str, records: list[dict]) -> list[dict]:
    """Take the request records that have partners (request_partners, their cut's --with) off them when their zone
    leaves the landing set NAME (cmd_set), held records too (SPEC v5.5 §17 step 8). Each such folder is released
    (codeteam_jj.release_folder); released, or not on its partners, the record loses partners, v55_set and
    merge_parents and is saved, with one line. A released folder's base and zone_boundary follow its new Wuji
    base when available. A record whose folder is gone has nothing to release: it only loses
    those keys. A release ccwuji refuses with exit 3 (it conflicts) leaves the record as it is, its folder on its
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
        for key in ("partners", "v55_set", "merge_parents"):
            rec.pop(key, None)
        team.save_wo(rec)
        ports.emit(f"set {name}: {rec['wo']} taken out of the set")
    return conflicted
