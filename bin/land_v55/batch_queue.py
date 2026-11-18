from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def batch_queue(team: Team, cfg: Path) -> list[str]:
    """The approved squashes a batch lands (SPEC v5.5 §8, G6): each zone's squash out (zone_squash, asked only of
    zones with a folder, as it runs jj there) that has an approval, ordered by the time of that approval
    (approvals/<id>.json "approved"), ties by change ID."""
    queued = []
    for zone in host.v55_zones(team):
        if not (team.root / "zwt" / zone).is_dir():
            continue
        change_id = host.zone_squash(team, zone, cfg)
        if change_id is not None and host.approved_commit(team, change_id) is not None:
            queued.append(change_id)
    return sorted(queued, key=lambda change_id: (_approved(team, change_id), change_id))


def _approved(team: Team, change_id: str) -> object:
    """When the change's approval was recorded, as a datetime: save_approval writes the time with its UTC offset, so
    approvals recorded under different offsets still order by time."""
    record = host.json.loads((team.dir / "approvals" / f"{change_id}.json").read_text())
    return host.dt.datetime.fromisoformat(record["approved"])
