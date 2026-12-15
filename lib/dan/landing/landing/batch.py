from __future__ import annotations

import datetime as dt

import dan.landing.approval.verify as approval_verify
import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.folders.membership as folders_membership
import dan.landing.landing.holds as landing_holds
import dan.landing.landing.integration as landing_integration
from dan.landing.approval.records import approval_files
from dan.landing.documents.squash import request_squash_ref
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
    land-hold CHANGE), which counts as unapproved. A zone a landing set holds (landing_set, §17) queues only when every
    member zone's squash out is approved (so none is held); the set's members then queue together, in set order, at
    the place the latest of their approvals takes. A set with any member unapproved or held waits whole: none of its
    members queues. At most one squash of a zone queues, a request squash counting as its ref's zone
    (request_squash_ref): the earliest-approved queues and the later ones wait, a set whole. The zones go with the
    queue: land_batch takes each member's zone from it."""
    approved = _approved(ports, team)
    places = {}
    for zone in approved:
        held = folders_membership.landing_set(ports, team, zone)
        zones = (zone,) if held is None else tuple(held["zones"])
        if all(member in approved for member in zones):
            places[zones] = max(approved[member] for member in zones)
    queue, taken = {}, set()
    for zones in sorted(places, key=places.__getitem__):
        real = {_real_zone(ports, team, zone) for zone in zones}
        if real & taken:
            continue
        taken |= real
        queue.update({approved[zone][1]: zone for zone in zones})
    return queue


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
        change_id = landing_integration.zone_squash(ports, team, zone)
        commit = (
            None
            if change_id is None or change_id in holds
            else landing_integration.zone_squash_commit(ports, team, zone)
        )
        record = approval_verify.standing_approval(ports, team, zone, commit)
        if record is not None:
            approved[zone] = (dt.datetime.fromisoformat(record["approved"]), change_id)
    return approved


def _real_zone(ports: LandingPorts, team: Team, zone: str) -> str:
    """The zone a squash belongs to: a docs key's ref's zone, else the zone itself."""
    ref = request_squash_ref(ports, team, zone)
    return zone if ref is None else ref[0]
