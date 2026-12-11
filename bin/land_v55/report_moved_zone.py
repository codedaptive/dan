from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# {zone: sorted commit IDs} of the conflicted set each zone's coordinator was last told about in a not-moved REQUEST.
_SENT_FILE = "v55-fold-sent.json"


def report_moved_zone(team: Team, key: str, move: codeteam_jj.ZoneMove, base: str, change_id: str | None,
                      approved: str | None) -> None:
    """A zone's conflicts go to its coordinator as a REQUEST, each commit with its files ("<commit>: <file>, <file>",
    commits joined by "; "): the move's, or for a conflicted move that names none, the paused replay `ccwuji status`
    reports in the zone folder. A conflicted move (status "conflicted", the zone left in place) names the conflicts to
    resolve before it moves onto base at the next pass (when every conflicted file is a receipt, it says these are
    receipts, not work, that the zone takes base's receipts and Wuji 0.9.3 settles them itself: SPEC v5.5 §11's step
    this does not settle, which waits for Wuji 0.9.3); it is sent once per set of conflicted commits, not at every pass (SPEC v5.5 §9 step 3, the message), against the set last sent for the zone
    in team.dir's v55-fold-sent.json, which a move clears. A zone that moved with conflicts (in its commits, or its
    squash out conflicted) names them at every pass. Either names the squash commit when no conflict is
    listed, and says "none listed" when there is no squash commit either (ccwuji may refuse with an empty map). The
    squash out (change_id, read before the move, names it in the lines) keeps its approval (at approved, read before the
    move) when unchanged (settled S-3): re-recorded at the moved commit under the zone through rerecord_if_approved, so
    an approval dropped during the move (a send-back or withdrawal) stays dropped. A changed squash goes to
    keep_moved_approval. A pending squash (not approved yet) needs nothing here; move_zones_onto prints why a
    record it did not pass was not kept (unkept_approval)."""
    conflicts = move.conflicts or (_paused_conflicts(team, key) if move.status == "conflicted" else {})
    where = "; ".join(f"{commit}: {', '.join(paths)}" for commit, paths in conflicts.items()) or move.squash_commit
    where = f" in {where}" if where else ", none listed"
    coordinator = host.zone_coordinator(team, key.removeprefix("zone/"))
    if move.status == "conflicted":
        if _record_sent(team, key, sorted(conflicts)):
            what = (f"conflicts in receipt files only{where}; these are receipts, not work: the zone takes {base}'s "
                    "receipts, and Wuji 0.9.3 settles them itself" if _receipts_only(conflicts)
                    else f"conflicts to resolve{where}")
            team.notify(coordinator, "REQUEST", f"{key} not moved: {what}; it moves onto {base} "
                                                "at the next pass once none is left")
    else:
        _record_sent(team, key, None)
        if move.squash == "conflicted" or move.conflicts:
            team.notify(coordinator, "REQUEST", f"{key} moved onto {base}, with conflicts{where}")
    if move.squash == "unchanged":
        zone = key.removeprefix("zone/")
        if host.rerecord_if_approved(team, zone, approved, lambda: host.save_approval(
                team, zone, move.squash_commit, "re-record", approved)):
            print(f"re-recorded {change_id} {move.squash_commit} (moved, unchanged)")
    elif move.squash == "changed":
        host.keep_moved_approval(team, key, move, base, change_id, approved)


def _paused_conflicts(team: Team, key: str) -> dict[str, tuple[str, ...]]:
    # Wuji 0.9.4 pauses a conflicted replay in the zone folder, and the after-publish line naming it is not parsed
    # into the move's conflicts; `ccwuji status` names the paused commit and its files.
    folder = team.root / "zwt" / key.removeprefix("zone/")
    if not folder.is_dir():
        return {}
    try:
        paused = host.codeteam_jj.codeteam_ccwuji(["status"], folder, actor=None).get("paused")
    except host.codeteam_jj.JjError:
        return {}
    return {paused["commit"]: tuple(paused["files"])} if paused and paused["files"] else {}


def _receipts_only(conflicts: dict[str, tuple[str, ...]]) -> bool:
    # SPEC v5.5 §11 "A conflict only on receipt files": every conflicted file (at least one) is a receipt, under
    # validation/jin/ or .jin/ at the repo root (receipt_path), the same rule as drain_items._receipts_only.
    paths = [path for paths in conflicts.values() for path in paths]
    return bool(paths) and all(host.receipt_path(p) for p in paths)


def _record_sent(team: Team, key: str, commits: list[str] | None) -> bool:
    # Sets key's zone's entry to commits (None removes it) and says whether that changed it; the file is written only
    # on a change, so a repeat pass leaves it alone.
    path, zone = team.dir / _SENT_FILE, key.removeprefix("zone/")
    sent = host.json_or_none(path) or {}
    if sent.get(zone) == commits:
        return False
    if commits is None:
        del sent[zone]
    else:
        sent[zone] = commits
    host.save_record(path, sent)
    return True
