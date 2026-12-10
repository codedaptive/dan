from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_published_zones(team: Team, zone: str, change: str, step: str) -> None:
    """A publish's zone moves (§9): every v55 zone moves onto base (but one a landing holds, or one ccwuji refused under an unchanged
    refused_key; none moves while `zone` is such a one), naming `zone`, the publishing change's, as the
    published one, and each other zone the record marks published (a batch's member zones, marked by mark_published_moves)
    alone, as published (move_zones_onto). The publish stands when the moves raise. A JjError, ValueError or OSError exits 1
    with `{step} {change}: moves after the publish failed: ...` (any other exception propagates): one snapshot of which
    zones have a zwt folder decides both parts of MOVES_FILE, the failures, conflicted and refused moves and published marks it held for zones with no
    folder (folderless_failures, reading the record through moves_record, so one that is missing or not a JSON object
    counts as empty) and "failed-after-publish" for every zone with a folder, carrying PUBLISHED_MARK for `zone` and for
    each zone the record already marked (unmoved_published), for the next queue-run pass, saved through
    save_moves_record, which keeps a value another writer recorded since that read where this call keeps none or the
    value carries PUBLISHED_MARK and this call's does not. move_zones_onto itself first saves
    every zone it is about to move as "failed-after-publish" (PUBLISHED_MARK for the published and marked ones), so a
    command that dies mid-moves, which this failure path does not catch, leaves them for retry_zone_moves. A publish
    cleans no zone folder's build output (SPEC-build-output-clean §2). publish_landing calls it, or moves_after_lock
    once the landing lock is released and before its command returns."""
    try:
        host.move_zones_onto(team, team.m.get("base", "main"), host.v55_zones(team), published=zone)
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        zones = host.v55_zones(team)
        with_folder = {z for z in zones if (team.root / "zwt" / z).is_dir()}
        path = team.dir / host.MOVES_FILE
        previous = host.moves_record(path)
        marked = {zone, *host.unmoved_published(previous)}
        kept = host.folderless_failures(zones, with_folder, previous)
        kept |= {z: (host.PUBLISHED_MARK if z in marked else "") + "failed-after-publish" for z in with_folder}
        host.save_moves_record(path, kept, previous)
        host.die(f"{step} {change}: moves after the publish failed: {e}; every zone with a folder is retried at the "
                 "next queue-run pass that gets past its checks, and a failed zone with no folder stays listed until "
                 "its folder returns", 1)
