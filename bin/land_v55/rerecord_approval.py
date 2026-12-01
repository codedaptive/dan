from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerecord_approval(team: Team, change: str, change_id: str, zone: str, current: str, previous: str | None,
                      cfg: Path) -> None:
    """Move the approval of the zone's squash out to its current commit when kept_approval keeps it: the diff unchanged
    since (settled S-3), or only Kong's recorded fix since the commit he reviewed; exit 3 otherwise. A move saved tells
    the integration builder (ready_to_builder); an approval already at current tells no one. change and change_id
    only name the squash in the printed lines and the builder's READY."""
    if previous is None:
        host.die(f"approve {change}: no approval recorded; review it and approve {change} <commit>")
    if previous == current:
        print(f"approved {change_id} {current} (unchanged)")
        return
    kept = host.kept_approval(team, zone, previous, current, cfg)
    if kept is None:
        host.die(f"approve {change}: changed since its approval at {previous}; review show --since-approval, then "
            f"approve {change} {current}", host.GATE)
    host.save_kept_approval(team, zone, change_id, current, kept, previous)
    host.ready_to_builder(team, zone, change_id, current)
