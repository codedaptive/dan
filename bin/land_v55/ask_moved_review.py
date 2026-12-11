from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ask_moved_review(team: Team, key: str, change_id: str | None, base: str) -> None:
    """Send Kong (the guard) a REQUEST to review key's squash out (change_id), whose approval did not survive its
    move onto base: keep_moved_approval for a changed squash whose approval it cannot keep, recheck_moved_approval
    for one whose move left no settled squash."""
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                f"{change_id} of {key} changed in the move onto {base}; review it: show {change_id} --since-approval")
