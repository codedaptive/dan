from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def report_moved_zone(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                      cfg: Path) -> None:
    """A moved zone's conflicts go to its coordinator; its squash out (change_id, read before the move) keeps its
    approval when unchanged (settled S-3). A changed squash goes to keep_moved_approval. A pending squash (not
    approved yet) needs nothing."""
    if move.squash == "conflicted" or move.conflicts:
        where = "; ".join(f"{commit} {', '.join(paths)}" for commit, paths in move.conflicts.items()) or move.squash_commit
        team.notify(host.zone_coordinator(team, key.removeprefix("zone/")), "REQUEST",
                    f"{key} has conflicts after the move onto {base}: {where}")
    if move.squash == "unchanged":
        host.save_approval(team, change_id, move.squash_commit, "re-record", host.approved_commit(team, change_id))
        print(f"re-recorded {change_id} {move.squash_commit} (moved, unchanged)")
    elif move.squash == "changed":
        host.keep_moved_approval(team, key, move, base, change_id, cfg)
