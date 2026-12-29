from __future__ import annotations

import json

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.landing.integration as landing_integration
import dan.landing.publication.followups as publication_followups
import dan.landing.folders.partner_words as folders_partner_words
import dan.landing.folders.retired_zone_set as folders_retired_zone_set
from dan.landing.land_files import (
    SETS_FILE,
)
from dan.landing.folders.bound_member import bound_member
from dan.landing.folders.wuji_partners import wuji_partners
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_set(ports: LandingPorts, team: Team, zone: str) -> dict | None:
    """The landing set holding the zone (SPEC v5.5 §17), read from SETS_FILE: the set's record ("members" in landing
    order, as [{"zone", "wo"}, ...], "named", "g4") with its "name" and the zone's "partners", the set's
    other member zones in set order; None when no set holds the zone. A zone is in one set at a time."""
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
    """The bound live set, or when no live set holds the zone, the retired set its squash names (SPEC v5.5 §17).
    Return the name and member zones in landing order, or None for an independent squash."""
    record = zone_set(ports, team, zone)
    if record is None:
        record = folders_retired_zone_set.retired_zone_set(ports, team, zone)
        if record is None:
            return None
    elif not _bound(ports, team, zone, record["members"]):
        return None
    return {"name": record["name"], "zones": [member["zone"] for member in record["members"]]}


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


