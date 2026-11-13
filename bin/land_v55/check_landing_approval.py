from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_landing_approval(team: Team, change: str, change_id: str, current: str, cfg: Path) -> None:
    """The change needs an approval at its current commit; one at an earlier commit is re-recorded when the diff is
    unchanged since (settled S-3), and refused with exit 3 when it changed."""
    approved = host.approved_commit(team, change_id)
    if approved is None:
        host.die(f"land-change {change}: no approval recorded")
    if approved == current:
        return
    if not host.codeteam_jj.unchanged_since(team.repo, change_id, approved, config=cfg):
        host.die(f"land-change {change}: changed since its approval at {approved}; Kong reviews it again", host.GATE)
    host.save_approval(team, change_id, current, "re-record", approved)
    print(f"re-recorded {change_id} {current} (no change since {approved})")
