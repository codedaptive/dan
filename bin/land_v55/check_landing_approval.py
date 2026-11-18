from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_landing_approval(team: Team, change: str, change_id: str, current: str, cfg: Path) -> None:
    """The change needs an approval at its current commit; one at an earlier commit is re-recorded when kept_approval
    keeps it (the diff unchanged since, settled S-3, or only Kong's recorded fix since the commit he reviewed), and
    refused with exit 3 otherwise."""
    approved = host.approved_commit(team, change_id)
    if approved is None:
        host.die(f"land-change {change}: no approval recorded")
    if approved == current:
        return
    kept = host.kept_approval(team, change_id, approved, current, cfg)
    if kept is None:
        host.die(f"land-change {change}: changed since its approval at {approved}; Kong reviews it again", host.GATE)
    how, since = kept
    host.save_approval(team, change_id, current, how, approved)
    print(f"re-recorded {change_id} {current} ({'no change' if how == 're-record' else 'only the recorded fix'} since "
          f"{since})")
