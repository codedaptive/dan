from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def move_zones_onto(team: Team, base: str, zones: list[str], cfg: Path) -> None:
    """§9.2-9.3: move each of these zones that has a folder onto base and act on each result. Zones the library puts
    off (a held ZIT lock, a request folder on the work) and zones whose move failed (a divergent squash included,
    kept as "failed: <error>") stay in MOVES_FILE for the next queue-run pass. A failure is printed and sent to the
    orchestrator as a NOTE once per zone and error: a repeat of the failure the record already holds is silent. Each
    zone's squash out and its approval are read before the moves."""
    path = team.dir / host.MOVES_FILE
    previous = host.json.loads(path.read_text()) if path.is_file() else {}
    folders = {f"zone/{z}": team.root / "zwt" / z for z in zones if (team.root / "zwt" / z).is_dir()}
    squashes = {key: change_id for key, folder in folders.items()
                if (change_id := host.codeteam_jj.squash_out(team.repo, folder, base, key, config=cfg))}
    approved = {key: commit for key, change_id in squashes.items() if (commit := host.approved_commit(team, change_id))}
    kept = {}
    for key, move in host.codeteam_jj.move_zones(team.repo, base, folders, config=cfg, approved=approved).items():
        zone = key.removeprefix("zone/")
        if move.status in ("later", "requests"):
            kept[zone] = move.status
            print(f"{key}: {move.status}, moved at a later pass")
        elif move.status == "failed":
            kept[zone] = f"failed: {move.error}"
            if previous.get(zone) != kept[zone]:
                print(f"{key}: {kept[zone]}")
                team.notify(team.c("orchestrator", "orc"), "NOTE", f"move of {key} failed: {move.error}")
        else:
            print(f"{key}: {move.status}")
            host.report_moved_zone(team, key, move, base, squashes.get(key), cfg)
    if kept:
        host.save_record(path, kept)
    else:
        path.unlink(missing_ok=True)
