from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def report_moved_zone(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                      approved: str | None, cfg: Path) -> None:
    """A moved zone's conflicts go to its coordinator; its squash out (change_id, read before the move, names it in
    the lines) keeps its approval (at approved, read before the move) when unchanged (settled S-3): re-recorded at the
    moved commit under the zone through rerecord_if_approved, so an approval dropped during the move (a send-back or
    withdrawal) stays dropped. A changed squash goes to keep_moved_approval. A pending squash (not approved yet) needs
    nothing."""
    if move.squash == "conflicted" or move.conflicts:
        where = "; ".join(f"{commit} {', '.join(paths)}" for commit, paths in move.conflicts.items()) or move.squash_commit
        team.notify(host.zone_coordinator(team, key.removeprefix("zone/")), "REQUEST",
                    f"{key} has conflicts after the move onto {base}: {where}")
    if move.squash == "unchanged":
        zone = key.removeprefix("zone/")
        if host.rerecord_if_approved(team, zone, approved, lambda: host.save_approval(
                team, zone, move.squash_commit, "re-record", approved)):
            print(f"re-recorded {change_id} {move.squash_commit} (moved, unchanged)")
    elif move.squash == "changed":
        host.keep_moved_approval(team, key, move, base, change_id, approved, cfg)
