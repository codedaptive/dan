from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def report_moved_zone(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                      cfg: Path) -> None:
    """A moved zone's conflicts go to its coordinator; its squash out (change_id, read before the move) keeps its
    approval when unchanged (settled S-3). A changed squash keeps its approval when kept_approval keeps it (only
    Kong's recorded fix since the commit he reviewed, S-64), else goes to Kong; a jj failure in that check
    goes to Kong too, rather than raising and stopping the later zones' reports and the moves record. A pending
    squash (not approved yet) needs nothing."""
    if move.squash == "conflicted" or move.conflicts:
        where = "; ".join(f"{commit} {', '.join(paths)}" for commit, paths in move.conflicts.items()) or move.squash_commit
        team.notify(host.zone_coordinator(team, key.removeprefix("zone/")), "REQUEST",
                    f"{key} has conflicts after the move onto {base}: {where}")
    if move.squash == "unchanged":
        host.save_approval(team, change_id, move.squash_commit, "re-record", host.approved_commit(team, change_id))
        print(f"re-recorded {change_id} {move.squash_commit} (moved, unchanged)")
    elif move.squash == "changed":
        approved = host.approved_commit(team, change_id)
        try:
            kept = None if approved is None else host.kept_approval(team, change_id, approved, move.squash_commit, cfg)
        except host.codeteam_jj.JjError:
            kept = None
        if kept is None:
            team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                        f"{change_id} of {key} changed in the move onto {base}; review it: show {change_id} --since-approval")
            return
        how, since = kept
        host.save_approval(team, change_id, move.squash_commit, how, approved)
        print(f"re-recorded {change_id} {move.squash_commit} "
              f"(moved, {'no change' if how == 're-record' else 'only the recorded fix'} since {since})")
