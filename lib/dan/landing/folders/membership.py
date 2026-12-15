from __future__ import annotations

import json
from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.integration as landing_integration
import dan.landing.publication.followups as publication_followups
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.shared.records import request_names
from dan.model.errors import GitError, JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def zone_set(ports: LandingPorts, team: Team, zone: str) -> dict | None:
    """The landing set holding the zone (SPEC v5.5 §17), read from SETS_FILE: the set's record ("members" in landing
    order, as [{"zone", "wo"}, ...], "named", "squashed", "g4") with its "name" and the zone's "partners", the set's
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
    refuses) the answer is the partners wo-cut --with wrote in land's record. A request with no record has none."""
    path = team.wo_file(wo)
    if not ports.files.exists(path):
        return []
    record = json.loads(ports.files.read_text(path))
    return _wuji_partners(ports, record.get("tree")) or record.get("partners") or []


def _wuji_partners(ports: LandingPorts, tree: str | None) -> list[str]:
    if not tree or not ports.files.is_dir(Path(tree)):
        return []
    try:
        answer = ports.history.codeteam_ccwuji(["status"], tree, actor=None)
    except JjError:
        return []
    # Wuji knows a request by its workspace name, rwt-<wo> (wuji_partner); the word names it by its work order.
    return [
        f"{p['zone']}/{p['request'].removeprefix('rwt-')}" if p.get("request") else p["zone"]
        for p in answer.get("partners", ())
    ]


def landing_set(ports: LandingPorts, team: Team, zone: str) -> dict | None:
    """The landing set (SPEC v5.5 §17) named in SETS_FILE that holds zone, as {"name", "zones": its member zones in
    the set's landing order}; None when the file is absent, no set holds the zone, or the zone's squash out names none
    of the set's bound requests (a squash or work orders that cannot be read keep the set). It refuses nothing, so the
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
    """Whether the zone's squash out names one of the members' requests; True when it or its work orders are unread."""
    commit = landing_integration.zone_squash_commit(ports, team, zone)
    wos = None if commit is None else publication_followups.squash_wos(ports, team.repo, commit)
    return wos is None or bool(set(wos) & {member["wo"] for member in members})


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
    branch = f"refs/heads/zone/{zone}"
    try:
        commits = ports.git_history.log(
            str(team.repo), (branch,), exclude=(f"refs/heads/{team.m.get('base', 'main')}",)
        )
    except GitError:
        # The first cut can precede creation of the zone branch. Advice must not block a cut.
        return
    named = {zone, *(word.partition("/")[0] for word in partners)}
    seen = set()
    for commit in commits:
        for wo in request_names(commit.message):
            if not wo or wo in seen or Path(wo).name != wo:
                continue
            seen.add(wo)
            for word in _cut_partners(ports, team, zone, wo):
                partner = word.partition("/")[0]
                if partner and partner not in named:
                    named.add(partner)
                    ports.emit(f"zone/{zone}'s head needs {partner}'s commits (via {commit.oid[:12]}); "
                               f"cut with --with {partner}", file=ports.stderr())


def _cut_partners(ports: LandingPorts, team: Team, zone: str, wo: str) -> list[str]:
    """A recut can have a live record while the previous join is still in the retired one."""
    live = team.wo_file(wo)
    for path in (live, live.with_suffix(".retired.json")):
        if ports.files.exists(path):
            try:
                record = _read_record(ports, path)
            except OSError:
                continue
            if isinstance(record, dict) and record.get("zone") == zone and "joined" in record:
                words = record.get("partners")
                return [word for word in words if isinstance(word, str)] if isinstance(words, list) else []
    return []
