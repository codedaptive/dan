from __future__ import annotations

import datetime as dt

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.approved_squash as landing_approved_squash
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.set_unapproved as landing_set_unapproved
from dan.landing.approval.records import approval_files
from dan.landing.documents.squash import request_squash_ref
from dan.landing.features.feature_unit import feature_unit
from dan.landing.features.producers_first import producers_first
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def batch_queue(ports: LandingPorts, team: Team) -> dict[str, str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6), as {change_id: its zone} in landing order: each zone's
    squash out (zone_squash), and the request squash of each `docs:<request>` key an approval record names
    (approval_files), that has an
    approval (approval_record of the zone or key, at the squash's commit, zone_squash_commit, for an old-form record),
    ordered by the time of that approval ("approved"), ties by change ID.
    The approval counts only at its own commit or forward of it (standing_approval): a squash at a commit made before
    the approval, or one whose order against it cannot be read, does not queue. A zone whose squash does not resolve
    to one commit (a divergent squash) does not queue, nor does one whose squash's change ID is held (squash_holds,
    land-hold CHANGE), which counts as unapproved. Squashes that land together (_unit) queue at the place the latest of
    their approvals takes, a set in set order and a feature's producers first; while any of them waits, none queues. At
    most one squash of a zone queues, a request squash counting as its ref's zone (request_squash_ref): the
    earliest-approved queues and the later ones wait, those that land together whole. The zones go with the queue:
    land_batch takes each member's zone from it."""
    approved = _approved(ports, team)
    features = FeatureStore(ports, team).read()
    units = {}
    for zone in approved:
        if unit := _unit(ports, team, features, approved, zone):
            units[frozenset(unit)] = unit
    queue, taken = {}, set()
    for unit in sorted(units.values(), key=lambda unit: max(approved[zone] for zone in unit)):
        real = {_real_zone(ports, team, zone) for zone in unit}
        if real & taken:
            continue
        taken |= real
        queue.update(_ordered(features, approved, unit))
    return queue


def feature_queue(ports: LandingPorts, team: Team, what: str, change_id: str, zone: str) -> dict[str, str] | None:
    """For zone's squash change_id in an open feature (SPEC v5.5 §17A step 4), everything that lands with it, as a
    batch queue, producers first; refused (exit 5), naming what waits, while any of it does. None when it is in no
    open feature."""
    features = FeatureStore(ports, team).read()
    parents, changes, waits = feature_unit(features, change_id)
    if not parents:
        return None
    approved = _approved(ports, team)
    ready = {approved_id for _, approved_id in approved.values()}
    waits += [f"{change} waits for its approval" for change in sorted(changes - ready)]
    unit = None if waits else _unit(ports, team, features, approved, zone)
    if unit is None:
        die(ports, f"{what}: feature {', '.join(parents)} lands whole: {'; '.join(waits) or 'a linked squash waits'}")
    return _ordered(features, approved, unit)


def _unit(ports: LandingPorts, team: Team, features: dict, approved: dict, zone: str) -> list[str] | None:
    """The zones that land with zone, itself among them: every member of its landing set (landing_set, §17), in set
    order, and every zone whose squash holds a child of its features (feature_unit, §17A). None when any of them
    waits."""
    zone_of = {change_id: name for name, (_, change_id) in approved.items()}
    unit, todo = {}, [zone]
    while todo:
        zone = todo.pop(0)
        if zone in unit:
            continue
        held = folders_membership.landing_set(ports, team, zone)
        if held is not None and landing_set_unapproved.set_unapproved(ports, team, held):
            return None
        for member in (zone,) if held is None else held["zones"]:
            _, changes, waits = feature_unit(features, approved[member][1])
            if waits or not changes <= zone_of.keys():
                return None
            unit[member] = None
            todo.extend(sorted(zone_of[change_id] for change_id in changes))
    return list(unit)


def _ordered(features: dict, approved: dict, unit: list[str]) -> dict[str, str]:
    """The unit as {change_id: zone}: in the order given (a set's), or, with a feature in it, in approval order with
    producers first."""
    zone_of = {approved[zone][1]: zone for zone in unit}
    changes = list(zone_of)
    if any(feature_unit(features, change_id)[0] for change_id in changes):
        changes.sort(key=lambda change_id: (approved[zone_of[change_id]][0], change_id))
    return {change_id: zone_of[change_id] for change_id in producers_first(features, changes)}


def _approved(ports: LandingPorts, team: Team) -> dict[str, tuple]:
    """{zone or docs key: (its standing approval's time, its change ID)} for each squash out that is approved and not
    held."""
    approved = {}
    holds = landing_holds.squash_holds(ports, team)
    docs = [
        record["zone"]
        for _, record in approval_files(ports, team)
        if str(record.get("zone")).startswith("docs:") and record.get("published") is not True
    ]
    for zone in [*folders_coordinators.v55_zones(team), *dict.fromkeys(docs)]:
        if found := landing_approved_squash.approved_squash(ports, team, zone, holds):
            change_id, record = found
            approved[zone] = (dt.datetime.fromisoformat(record["approved"]), change_id)
    return approved


def _real_zone(ports: LandingPorts, team: Team, zone: str) -> str:
    """The zone a squash belongs to: a docs key's ref's zone, else the zone itself."""
    ref = request_squash_ref(ports, team, zone)
    return zone if ref is None else ref[0]
