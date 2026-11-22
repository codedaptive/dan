from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def batch_queue(team: Team, cfg: Path) -> dict[str, str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6), as {change_id: its zone} in landing order: each zone's
    squash out (zone_squash, asked only of zones with a folder, as it runs jj there) that has an approval, ordered by
    the time of that approval (approvals/<id>.json "approved"), ties by change ID. A zone in a landing set (zone_set,
    §17) queues only when every member zone's squash out is approved; the set's members then queue together, in set
    order, at the place the latest of their approvals takes. A set with any member unapproved waits whole: none of its
    members queues. The zones go with the queue so land_batch still knows a member's set when the member is withdrawn
    before it lands."""
    approved = {}
    for zone in host.v55_zones(team):
        if not (team.root / "zwt" / zone).is_dir():
            continue
        change_id = host.zone_squash(team, zone, cfg)
        if change_id is not None and host.approved_commit(team, change_id) is not None:
            approved[zone] = change_id
    # Keyed by the member zones in set order, so each member of one set yields the same entry once.
    places = {}
    for zone in approved:
        held = host.zone_set(team, zone)
        zones = (zone,) if held is None else tuple(member["zone"] for member in held["members"])
        if all(member in approved for member in zones):
            places[zones] = max((_approved(team, approved[member]), approved[member]) for member in zones)
    return {approved[zone]: zone for zones in sorted(places, key=places.__getitem__) for zone in zones}


def _approved(team: Team, change_id: str) -> object:
    """When the change's approval was recorded, as a datetime: save_approval writes the time with its UTC offset, so
    approvals recorded under different offsets still order by time."""
    record = host.json.loads((team.dir / "approvals" / f"{change_id}.json").read_text())
    return host.dt.datetime.fromisoformat(record["approved"])
