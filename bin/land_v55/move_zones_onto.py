from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_zones_onto(team: Team, base: str, zones: list[str], cfg: Path) -> None:
    """§9.2-9.3: move each of these zones that has a folder onto base and act on each result. Zones the library puts
    off (a held ZIT lock, a request folder on the work) and zones whose move failed (a divergent squash included,
    kept as "failed: <error>") stay in MOVES_FILE for the next queue-run pass that gets past its restart and position
    checks. A failure is printed and sent to the orchestrator as a NOTE unless the record already holds that same
    failure for the zone. A zone with no folder whose record value is a failure ("failed: <error>" or
    "failed-after-publish") keeps that value, with no print and no NOTE; a put-off zone with no folder leaves the
    record. Each zone's squash out and its approval are read before the moves."""
    path = team.dir / host.MOVES_FILE
    previous = host.json.loads(path.read_text()) if path.is_file() else {}
    folders = {f"zone/{z}": team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    squashes = {key: change_id for key, folder in folders.items()
                if (change_id := host.codeteam_jj.squash_out(team.repo, folder, base, key, config=cfg))}
    approved = {key: commit for key, change_id in squashes.items() if (commit := host.approved_commit(team, change_id))}
    kept = _folderless_failures(zones, folders, previous)
    for key, move in host.codeteam_jj.move_zones(team.repo, base, folders, config=cfg, approved=approved).items():
        if move.status in ("later", "requests"):
            kept[key.removeprefix("zone/")] = move.status
            print(f"{key}: {move.status}, moved at a later pass")
        elif move.status == "failed":
            kept[key.removeprefix("zone/")] = _kept_failure(team, key, move.error, previous)
        else:
            print(f"{key}: {move.status}")
            host.report_moved_zone(team, key, move, base, squashes.get(key), cfg)
    if kept:
        host.save_record(path, kept)
    else:
        path.unlink(missing_ok=True)


def _kept_failure(team: Team, key: str, error: str, previous: dict) -> str:
    """The record value for a failed move of key; printed and sent to the orchestrator as a NOTE only when the
    previous record does not already hold it for that zone."""
    value = f"failed: {error}"
    if previous.get(key.removeprefix("zone/")) != value:
        print(f"{key}: {value}")
        team.notify(team.c("orchestrator", "orc"), "NOTE", f"move of {key} failed: {error}")
    return value


def _folderless_failures(zones: list[str], folders: dict, previous: dict) -> dict:
    """The previous record values of the zones with no folder whose move had failed: already reported, so kept as
    they are, unprinted. A pass that finds the zone's folder moves it, and the zone leaves the record when it moves;
    a pass whose zones omit it drops it (publish_landing's record after a raise lists only zones with a folder)."""
    return {z: previous[z] for z in zones
            if f"zone/{z}" not in folders and previous.get(z, "").startswith("failed")}
