from __future__ import annotations

import json
from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.integration as landing_integration
import dan.landing.publication.followups as publication_followups
import dan.landing.folders.partner_words as folders_partner_words
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.folders.bound_member import bound_member
from dan.landing.folders.head_partners import head_partners
from dan.landing.folders.wuji_partners import wuji_partners
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def zone_set(ports: LandingPorts, team: Team, zone: str) -> dict | None:
    """The landing set holding the zone (SPEC v5.5 §17), read from SETS_FILE: the set's record ("members" in landing
    order, as [{"zone", "wo"}, ...], "named", "g4") with its "name" and the zone's "partners", the set's
    other member zones in set order; None when no set holds the zone. A zone is in one set at a time (cmd_set refuses
    a second)."""
    path = team.dir / SETS_FILE
    if not ports.files.exists(path):
        return None
    for name, record in json.loads(ports.files.read_text(path)).items():
        zones = [member["zone"] for member in record["members"]]
        if zone in zones:
            return {**record, "name": name, "partners": [other for other in zones if other != zone]}
    return None


def request_partners(ports: LandingPorts, team: Team, zone: str, wo: str) -> list[str]:
    """The request's --with words (SPEC v5.5 §17 step 2): ZONE/REQUEST for a partner request, ZONE for a partner
    zone. Wuji's own answer comes first: the partners `ccwuji status` names in the record's tree. Wuji names no
    partner whose side adds nothing over the base, so when it names none (or the record has no folder, or ccwuji
    refuses) the answer is the partners wo-cut --with wrote in land's record. A partner request that is not open
    (partners.open_request) is named by its zone. A request with no record has none."""
    path = team.wo_file(wo)
    if not ports.files.exists(path):
        return []
    record = json.loads(ports.files.read_text(path))
    return folders_partner_words.partner_words(ports, team, wuji_partners(ports, record.get("tree")), record.get("partners"))


def landing_set(ports: LandingPorts, team: Team, zone: str) -> dict | None:
    """The landing set (SPEC v5.5 §17) named in SETS_FILE that holds zone, as {"name", "zones": its member zones in
    the set's landing order}; None when the file is absent, no set holds the zone, or the zone's squash out is not
    bound: it names no member's request, and no member of the zone is joined with its tip on zone/<zone> and not on
    base (a squash, work orders or history that cannot be read keep the set). It refuses nothing, so the
    queue, G6 and would-merge each decide what a set means for them."""
    path = team.dir / SETS_FILE
    if not is_file(path, ports=ports):
        return None
    for name, record in json.loads(ports.files.read_text(path)).items():
        zones = [member["zone"] for member in record["members"]]
        if zone in zones:
            return {"name": name, "zones": zones} if _bound(ports, team, zone, record["members"]) else None
    return None


def _bound(ports: LandingPorts, team: Team, zone: str, members: list[dict]) -> bool:
    """Whether the zone's squash out names a member's request, or a member of the zone is joined with its tip on
    zone/<zone> and not on base; True when the squash, its work orders or the history is unread."""
    commit = landing_integration.zone_squash_commit(ports, team, zone)
    wos = None if commit is None else publication_followups.squash_wos(ports, team.repo, commit)
    if wos is None:
        return True
    try:
        return bound_member(ports, team, zone, set(wos), members)
    except GitError:
        return True


def set_left_out(ports: LandingPorts, team: Team, name: str, why: tuple[str, str], change_id: str, zone: str) -> None:
    """A member of landing set `name` kept off integration by another member (`why`: "skipped" or "conflicted", and
    that member's change ID; SPEC v5.5 §17 step 6). Skipped: a "held" line, since the set waits whole for the next
    batch and nobody is told. Conflicted: the member's zone coordinator is told it comes back with its set, and a line
    says so."""
    if why[0] == "skipped":
        ports.emit(f"held {change_id}: {why[1]} was skipped; set {name} waits for the next batch")
        return
    team.notify(
        folders_coordinators.zone_coordinator(team, zone),
        "REQUEST",
        f"{change_id} comes back with its set {name}: {why[1]} conflicted on {team.integration}; the set "
        f"lands again whole once {why[1]} is squashed and approved again",
    )
    ports.emit(f"back with set {name}: {change_id} back to zone/{zone}")


def set_live_records(ports: LandingPorts, team: Team, zones: set[str], held: bool = False) -> list[dict]:
    """The live request records in the zones: each record under wo/*.json, but the landed and retired ones, that has a
    "workspace" and is not joined, nor held unless held is True (the release takes held ones too). A record that
    vanishes or is torn as it is read (joined or retired since the glob, or being written) is skipped."""
    records = [
        _read_record(ports, f)
        for f in sorted(ports.files.glob(team.dir / "wo", "*.json"))
        if not f.name.endswith((".landed.json", ".retired.json"))
    ]
    return [
        rec
        for rec in records
        if rec is not None
        and rec.get("zone") in zones
        and "workspace" in rec
        and not rec.get("joined")
        and (held or not rec.get("held"))
    ]


def _read_record(ports: LandingPorts, f: Path) -> dict | None:
    """The request record at f, or None when it is gone (joined or retired since the glob) or torn (being written)."""
    try:
        return json.loads(ports.files.read_text(f))
    except (FileNotFoundError, ValueError):
        return None


def warn_missing_partners(ports: LandingPorts, team: Team, zone: str, partners: list[str]) -> None:
    """Trace unpublished zone commits back to their cuts. A join can strip the partner parents."""
    named = {word.partition("/")[0] for word in partners}
    record_set = zone_set(ports, team, zone)
    via: dict[str, str] = {}
    for partner in head_partners(ports, team, zone, via=via):
        if partner in named:
            continue
        if record_set and partner in record_set["partners"]:
            advice = f"cut with --with {partner}"
        else:
            advice = f"name a set: codeteam-land {team.manifest} set NAME {zone}:WO {partner}:WO"
        ports.emit(f"zone/{zone}'s head needs {partner}'s commits (via {via[partner][:12]}); {advice}",
                   file=ports.stderr())
