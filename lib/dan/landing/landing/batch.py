from __future__ import annotations

import datetime as dt

import dan.landing.approval.verify as approval_verify
import dan.landing.folders.membership as folders_membership
import dan.landing.folders.squash_keys as folders_squash_keys
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.integration as landing_integration
from dan.landing.documents.squash import request_squash_ref
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.landing.feature_places import feature_places
from dan.landing.landing.left_out import left_out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def batch_queue(ports: LandingPorts, team: Team) -> dict[str, str]:
    """Return {change_id: zone or docs key} in standing approval order, ties by change ID (SPEC v5.5 §8, G6).
    Sets queue whole in member order at the last approval, and a ready feature whole, producers first
    (feature_places). The first group takes each real zone, including a docs key's ref zone. Print why each approved
    squash was left out: held, approval stale, set incomplete (naming missing members), feature waiting, zone taken,
    no squash out or divergent. A set-zone squash naming none of the set's requests stages alone with a line."""
    approved = _approved(ports, team)
    places, alone = _places(ports, team, approved)
    places = feature_places(ports, team, approved, places)
    queue, taken = {}, set()
    for zones in sorted(places, key=places.__getitem__):
        real = {_real_zone(ports, team, zone) for zone in zones}
        if overlap := real & taken:
            reason = f"zone {', '.join(sorted(overlap))} already lands a squash in this batch"
            for zone in zones:
                ports.emit(f"left out {approved[zone][1]} ({zone}): {reason}")
            continue
        taken |= real
        queue.update({approved[zone][1]: zone for zone in zones})
    for change_id, zone in queue.items():
        if zone not in alone:
            continue
        named = folders_membership.zone_set(ports, team, zone) or retired_zone_set(ports, team, zone)
        if named is not None:
            ports.emit(f"{zone} {change_id} staged alone: its squash names none of set {named['name']}'s requests")
    return queue


def _places(ports: LandingPorts, team: Team, approved: dict[str, tuple]) -> tuple[dict, set[str]]:
    places, alone = {}, set()
    for zone in approved:
        held = folders_membership.landing_set(ports, team, zone)
        if held is None:
            places[(zone,)] = approved[zone]
            if not zone.startswith("docs:"):
                alone.add(zone)
            continue
        zones = tuple(held["zones"])
        missing = [member for member in zones if member not in approved]
        if missing:
            ports.emit(f"left out {approved[zone][1]} ({zone}): set {held.get('name')} incomplete, "
                       f"waiting for {', '.join(missing)}")
            continue
        places[zones] = max(approved[member] for member in zones)
    return places, alone


def _approved(ports: LandingPorts, team: Team) -> dict[str, tuple]:
    """{zone or docs key: (its standing approval's time, its change ID)} for each squash out that is approved and not
    held."""
    approved = {}
    holds = landing_holds.squash_holds(ports, team)
    for zone in folders_squash_keys.squash_keys(ports, team):
        change_id = landing_integration.zone_squash(ports, team, zone)
        commit = (
            None
            if change_id is None or change_id in holds
            else landing_integration.zone_squash_commit(ports, team, zone)
        )
        record = approval_verify.standing_approval(ports, team, zone, commit)
        if record is not None:
            approved[zone] = (dt.datetime.fromisoformat(record["approved"]), change_id)
        elif line := left_out(ports, team, zone, change_id, commit, holds):
            ports.emit(line)
    return approved


def _real_zone(ports: LandingPorts, team: Team, zone: str) -> str:
    """The zone a squash belongs to: a docs key's ref's zone, else the zone itself."""
    ref = request_squash_ref(ports, team, zone)
    return zone if ref is None else ref[0]
