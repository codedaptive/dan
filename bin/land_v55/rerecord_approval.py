from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerecord_approval(team: Team, change: str, change_id: str, current: str, previous: str | None, cfg: Path) -> None:
    """Settled S-3: an approval moves to the change's current commit only when the diff between them is empty."""
    if previous is None:
        host.die(f"approve {change}: no approval recorded; review it and approve {change} <commit>")
    if previous == current:
        print(f"approved {change_id} {current} (unchanged)")
        return
    if not host.codeteam_jj.unchanged_since(team.repo, change_id, previous, config=cfg):
        host.die(f"approve {change}: changed since its approval at {previous}; review show --since-approval, then "
            f"approve {change} {current}", host.GATE)
    host.save_approval(team, change_id, current, "re-record", previous)
    print(f"re-recorded {change_id} {current} (no change since {previous})")
