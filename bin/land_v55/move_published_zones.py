from __future__ import annotations

host: object


def move_published_zones(team: Team, zone: str, change: str, step: str) -> None:
    """A publish's zone moves (§9): every v55 zone moves onto base (but one a landing holds, one already at base, or
    one ccwuji refused under an unchanged refused_key; while `zone` is such a refused one, only the zones the record
    marks published move), naming `zone`, the publishing change's, as the published one (none for a `docs:<request>`
    key: its zone moves plainly with the rest), and each other zone the
    record marks published (a batch's member zones, marked by
    mark_published_moves) alone, as published (move_zones_onto). The publish stands when the moves raise. A JjError,
    ValueError or OSError exits 1 with `{step} {change}: moves after the publish failed: ...` (any other exception
    propagates): one snapshot of which zones move (zone_movers: a zwt folder or a zone/<zone> branch) decides both parts
    of MOVES_FILE, the failures, conflicted and refused moves and published marks it held for zones with neither
    (folderless_failures, reading the record through moves_record, so one that is missing or not a JSON object counts as
    empty) and "failed-after-publish" for every zone that moves, carrying PUBLISHED_MARK for `zone` and for each zone
    the record already marked (unmoved_published) whose branch does not yet hold its newest published squash
    (zone_holds_published), for the next queue-run pass, saved through save_moves_record, which
    keeps a value another writer recorded since that read where this call keeps none or the value carries PUBLISHED_MARK
    and this call's does not. move_zones_onto itself first saves every zone it is about to move as
    "failed-after-publish" (PUBLISHED_MARK for the published and marked ones), so a command that dies mid-moves, which
    this failure path does not catch, leaves them for retry_zone_moves. A publish cleans no zone folder's build output
    (SPEC-build-output-clean §2). queue_zone_moves calls it, or moves_after_lock once the landing lock is released and
    before its command returns."""
    published = None if zone.startswith("docs:") else zone
    try:
        host.move_zones_onto(team, team.m.get("base", "main"), host.v55_zones(team), published=published)
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        zones = host.v55_zones(team)
        folders = {z: team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
        movers = set(host.zone_movers(team, zones, folders))
        path = team.dir / host.MOVES_FILE
        previous = host.moves_record(path)
        marked = {published, *(z for z in host.unmoved_published(previous) if not host.zone_holds_published(team, z))}
        kept = host.folderless_failures(zones, movers, previous)
        kept |= {z: (host.PUBLISHED_MARK if z in marked else "") + "failed-after-publish" for z in movers}
        host.save_moves_record(path, kept, previous)
        host.die(f"{step} {change}: moves after the publish failed: {e}; every zone with a folder or a branch is "
                 "retried at the next queue-run pass that gets past its checks, and a failed zone with neither stays listed "
                 "until one returns", 1)
