from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def report_moved_zone(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                      approved: str | None, cfg: Path) -> None:
    """A zone's conflicts go to its coordinator as a REQUEST, each commit with its files ("<commit>: <file>, <file>",
    commits joined by "; "). A refused move (status "conflicted", the zone left in place) names the conflicts to
    resolve before it moves onto base at the next pass, and, when the zone's tip is clean and only older commits are
    conflicted, the fold that clears them (fold_hint, from the oldest commit listed); a zone that moved with conflicts
    (in its commits, or its squash out conflicted) names them. Either names the squash commit when no conflict is
    listed, and says "none listed" when there is no squash commit either (mr may refuse with an empty map). The squash
    out (change_id, read before the move, names it in the lines) keeps its approval (at approved, read before the move)
    when unchanged (settled S-3): re-recorded at the moved commit under the zone through rerecord_if_approved, so an
    approval dropped during the move (a send-back or withdrawal) stays dropped. A changed squash goes to
    keep_moved_approval. A pending squash (not approved yet) needs nothing."""
    where = "; ".join(f"{commit}: {', '.join(paths)}" for commit, paths in move.conflicts.items()) or move.squash_commit
    where = f" in {where}" if where else ", none listed"
    coordinator = host.zone_coordinator(team, key.removeprefix("zone/"))
    if move.status == "conflicted":
        hint = _hint(team, key, move, cfg)
        team.notify(coordinator, "REQUEST", f"{key} not moved: conflicts to resolve{where}; it moves onto {base} at the "
                                            f"next pass once none is left{f'; {hint}' if hint else ''}")
    elif move.squash == "conflicted" or move.conflicts:
        team.notify(coordinator, "REQUEST", f"{key} moved onto {base}, with conflicts{where}")
    if move.squash == "unchanged":
        zone = key.removeprefix("zone/")
        if host.rerecord_if_approved(team, zone, approved, lambda: host.save_approval(
                team, zone, move.squash_commit, "re-record", approved)):
            print(f"re-recorded {change_id} {move.squash_commit} (moved, unchanged)")
    elif move.squash == "changed":
        host.keep_moved_approval(team, key, move, base, change_id, approved, cfg)


def _hint(team: Team, key: str, move: codeteam_jj.ZoneMove, cfg: Path) -> str | None:
    # move.conflicts runs oldest first. A failed jj read gives no hint: the REQUEST still names the conflicts to
    # resolve, and the fold line is only a help, so a read error must not stop the move report.
    if not move.conflicts:
        return None
    try:
        return host.fold_hint(team.repo, key, next(iter(move.conflicts)), cfg)
    except host.codeteam_jj.JjError:
        return None
