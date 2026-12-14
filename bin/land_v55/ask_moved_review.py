from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ask_moved_review(team: Team, key: str, change_id: str | None, base: str,
                     approved: str | None, commit: str | None) -> None:
    """Send Kong (the guard) a REQUEST to review key's squash out (change_id), whose approval did not survive its
    move onto base: keep_moved_approval for a changed squash whose approval it cannot keep, recheck_moved_approval
    for one whose move left no settled squash."""
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                f"{change_id} of {key} changed in the move onto {base}; review it: show {change_id} --since-approval"
                + _joined_requests(team, approved, commit))


def _joined_requests(team: Team, approved: str | None, commit: str | None) -> str:
    unknown = "; the requests joined since the approval are unknown"
    if approved is None or commit is None:
        return unknown
    before = host.squash_wos(team.repo, approved)
    if before is None:
        return unknown
    after = host.squash_wos(team.repo, commit)
    if after is None:
        return unknown
    names = sorted(set(after).difference(before))
    if not names:
        return "; no request joined since the approval"
    return "; requests joined since the approval: " + ", ".join(names)
