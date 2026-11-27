from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def batch_queue(team: Team, cfg: Path) -> dict[str, str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6), as {change_id: its zone} in landing order: each zone's
    squash out (zone_squash, asked only of zones with a folder, as it runs jj there) that has an approval
    (approval_record of the zone, at the squash's commit, zone_squash_commit, for an old-form record), ordered by the
    time of that approval ("approved"), ties by change ID. A zone whose squash does not resolve to one commit (a
    divergent squash) does not queue, nor does one whose squash's change ID is held (squash_holds, land-hold CHANGE),
    which counts as unapproved. A zone in a landing set (zone_set, §17) queues only when every member zone's
    squash out is approved; the set's members then queue together, in set order, at the place the latest of their
    approvals takes. A set with any member unapproved waits whole: none of its members queues. The zones go with the
    queue so land_batch still knows a member's set when the member is withdrawn before it lands."""
    approved = {}
    holds = host.squash_holds(team)
    for zone in host.v55_zones(team):
        if not (team.root / "zwt" / zone).is_dir():
            continue
        change_id = host.zone_squash(team, zone, cfg)
        commit = None if change_id is None or change_id in holds else host.zone_squash_commit(team, zone, cfg)
        record = None if commit is None else host.approval_record(team, zone, commit)
        if record is not None:
            # save_approval writes the time with its UTC offset, so approvals recorded under different offsets still
            # order by time.
            approved[zone] = (host.dt.datetime.fromisoformat(record["approved"]), change_id)
    # Keyed by the member zones in set order, so each member of one set yields the same entry once.
    places = {}
    for zone in approved:
        held = host.zone_set(team, zone)
        zones = (zone,) if held is None else tuple(member["zone"] for member in held["members"])
        if all(member in approved for member in zones):
            places[zones] = max(approved[member] for member in zones)
    return {approved[zone][1]: zone for zones in sorted(places, key=places.__getitem__) for zone in zones}
