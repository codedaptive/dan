from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def batch_queue(team: Team) -> dict[str, str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6), as {change_id: its zone} in landing order: each zone's
    squash out (zone_squash) that has an approval (approval_record of the zone, at the squash's commit,
    zone_squash_commit, for an old-form record), ordered by the time of that approval ("approved"), ties by change ID.
    The approval counts only at its own commit or forward of it (standing_approval): a squash at a commit made before
    the approval, or one whose order against it cannot be read, does not queue. A zone whose squash does not resolve
    to one commit (a divergent squash) does not queue, nor does one whose squash's change ID is held (squash_holds,
    land-hold CHANGE), which counts as unapproved. A zone a landing set holds (landing_set, §17) queues only when every
    member zone's squash out is approved (so none is held); the set's members then queue together, in set order, at
    the place the latest of their approvals takes. A set with any member unapproved or held waits whole: none of its
    members queues. The zones go with the queue: land_batch takes each member's zone from it."""
    approved = {}
    holds = host.squash_holds(team)
    for zone in host.v55_zones(team):
        change_id = host.zone_squash(team, zone)
        commit = None if change_id is None or change_id in holds else host.zone_squash_commit(team, zone)
        record = host.standing_approval(team, zone, commit)
        if record is not None:
            # save_approval writes the time with its UTC offset, so approvals recorded under different offsets still
            # order by time.
            approved[zone] = (host.dt.datetime.fromisoformat(record["approved"]), change_id)
    # Keyed by the member zones in set order, so each member of one set yields the same entry once.
    places = {}
    for zone in approved:
        held = host.landing_set(team, zone)
        zones = (zone,) if held is None else tuple(held["zones"])
        if all(member in approved for member in zones):
            places[zones] = max(approved[member] for member in zones)
    return {approved[zone][1]: zone for zones in sorted(places, key=places.__getitem__) for zone in zones}
