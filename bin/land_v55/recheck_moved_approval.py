from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def recheck_moved_approval(team: Team, key: str, base: str, change_id: str) -> None:
    """For a moved zone whose approval stood before the move but whose move named no settled squash (squash None or
    "conflicted", which report_moved_zone does not re-record): read the zone's squash commit after the move
    (zone_squash_commit) and, when the approval no longer stands for it (standing_approval), print "<key>: approval
    not re-recorded: <reason>" (unkept_approval) and ask Kong to review the squash out, change_id
    (ask_moved_review). With no approval record left (dropped during the move) it stays dropped: nothing is printed
    or sent."""
    zone = key.removeprefix("zone/")
    commit = host.zone_squash_commit(team, zone)
    if host.standing_approval(team, zone, commit) is not None:
        return
    reason = host.unkept_approval(team, zone, change_id, commit)
    if reason is None:
        return
    print(f"{key}: approval not re-recorded: {reason}")
    host.ask_moved_review(team, key, change_id, base, host.approved_commit(team, zone, commit), commit)
