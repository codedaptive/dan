from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_zones_onto(team: Team, base: str, zones: list[str], cfg: Path) -> None:
    """§9.2-9.3: move each of these zones that has a folder onto base and act on each result. Zones the library puts
    off (a held ZIT lock, a request folder on the work) and zones whose move failed (a divergent squash included,
    kept as "failed: <error>") stay in MOVES_FILE for the next queue-run pass that gets past its restart and position
    checks. A failure is printed and sent to the orchestrator as a NOTE unless the record already holds that same
    failure for the zone. A zone with no folder that these zones name, whose record value is a failure
    ("failed: <error>" or "failed-after-publish"), keeps that value, with no print and no NOTE; a zone these zones
    omit, and a put-off zone with no folder, leave the record. Which zones have a folder is decided once, by the
    snapshot taken before the moves. The record is read through moves_record, so one that is missing or not a JSON
    object counts as empty and is replaced, or removed when nothing is kept. Each zone's squash out and its approval
    (by zone, or an old-form approval at the squash's commit before the move) are read before the moves."""
    path = team.dir / host.MOVES_FILE
    previous = host.moves_record(path)
    folders = {f"zone/{z}": team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    squashes = {key: change_id for key, folder in folders.items()
                if (change_id := host.codeteam_jj.squash_out(team.repo, folder, base, key, config=cfg))}
    approved = {key: commit for key, change_id in squashes.items()
                if (commit := host.approved_commit(team, key.removeprefix("zone/"), _commit(team, change_id, cfg)))}
    kept = host.folderless_failures(zones, {key.removeprefix("zone/") for key in folders}, previous)
    for key, move in host.codeteam_jj.move_zones(team.repo, base, folders, config=cfg, approved=approved).items():
        if move.status in ("later", "requests"):
            kept[key.removeprefix("zone/")] = move.status
            print(f"{key}: {move.status}, moved at a later pass")
        elif move.status == "failed":
            kept[key.removeprefix("zone/")] = _kept_failure(team, key, move.error, previous)
        else:
            print(f"{key}: {move.status}")
            host.report_moved_zone(team, key, move, base, squashes.get(key), approved.get(key), cfg)
    if kept:
        host.save_record(path, kept)
    else:
        path.unlink(missing_ok=True)


def _commit(team: Team, change_id: str, cfg: Path) -> str | None:
    """The squash's current commit ID, for approved_commit to match an old-form approval, which needs its commit; or
    None when it does not resolve to one (a divergent squash, which move_zones reports as a failed move), and then
    only the zone's own unpublished approval matches."""
    try:
        return host.codeteam_jj.resolve_revision(team.repo, change_id, config=cfg)[1]
    except host.codeteam_jj.JjError:
        return None


def _kept_failure(team: Team, key: str, error: str, previous: dict) -> str:
    """The record value for a failed move of key; printed and sent to the orchestrator as a NOTE only when the
    previous record does not already hold it for that zone."""
    value = f"failed: {error}"
    if previous.get(key.removeprefix("zone/")) != value:
        print(f"{key}: {value}")
        team.notify(team.c("orchestrator", "orc"), "NOTE", f"move of {key} failed: {error}")
    return value

