from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerecord_approval(team: Team, change: str, change_id: str, current: str, previous: str | None, cfg: Path) -> None:
    """Move an approval to the change's current commit when kept_approval keeps it: the diff unchanged since (settled
    S-3), or only Kong's recorded fix since the commit he reviewed; exit 3 otherwise."""
    if previous is None:
        host.die(f"approve {change}: no approval recorded; review it and approve {change} <commit>")
    if previous == current:
        print(f"approved {change_id} {current} (unchanged)")
        return
    kept = host.kept_approval(team, change_id, previous, current, cfg)
    if kept is None:
        host.die(f"approve {change}: changed since its approval at {previous}; review show --since-approval, then "
            f"approve {change} {current}", host.GATE)
    how, since = kept
    host.save_approval(team, change_id, current, how, previous)
    print(f"re-recorded {change_id} {current} ({'no change' if how == 're-record' else 'only the recorded fix'} since "
          f"{since})")
