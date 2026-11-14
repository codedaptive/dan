from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def publish_landing(team: Team, change: str, rec: dict, folder: Path, cfg: Path, step: str = "land-verdict") -> None:
    """G8: move base to integration only if base is still where this tool recorded it. Refused, integration goes back
    to the base where it is now and the change lands again from G6 after accept-positions (exit 3): base is not
    recorded, so the next land-change stops at the §14.1 guard (exit 5) until the orchestrator accepts the moved base.
    A publish that fails any other way (a JjError or ValueError, exit 1 through jj_failures) leaves the landing waiting
    in LANDING_FILE with integration on the landed merge and base unmoved, or already on that merge when only the
    read-back after the move failed: `land-verdict <change> pass` retries the publish (when base had moved, it takes
    the refused path above) and `land-verdict <change> fail` puts integration back on the record's base.
    Published, §9 follows. The publish stands when the zone moves raise: every zone with a folder is kept in
    MOVES_FILE for the next queue-run pass, exit 1. `step` is the command that published (land-change or
    land-verdict); it names the move-failure message and is the reason the reset records."""
    base = team.m.get("base", "main")
    base_ref = f"refs/heads/{base}"
    expected = (host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}).get(base_ref)
    try:
        target = host.codeteam_jj.publish(folder, base, team.integration, expected, config=cfg)
    except host.codeteam_jj.PublishRefused as e:
        host.reset_landing(team, rec, folder, cfg, origin=e.position, step=step)
        host.die(f"publish refused: {e}; integration reset to {e.position}; once the orchestrator accepts the moved "
                 f"{base} (accept-positions), land it again from G6: land-change {rec['change_id']}", host.GATE)
    host.record_positions(team, {base_ref: target}, "publish")
    row = {"time": host.now(), "commit": target, "change_id": rec["change_id"], "zone": rec["zone"]}
    if "no_build" in rec:
        row["no_build"] = rec["no_build"]
    with (team.dir / host.PUBLISHED_FILE).open("a") as log:
        log.write(host.json.dumps(row) + "\n")
    (team.dir / host.LANDING_FILE).unlink()
    print(f"published {rec['change_id']} to {base} at {target}")
    for zone in team.zones:
        if zone != rec["zone"] and host.touches_zone(team.zones, rec["changed"], zone):
            team.notify(f"Coord-{zone}", "NOTE",
                        f"{rec['change_id']} from zone/{rec['zone']} is on {base} at {target}: it changes your code or "
                        f"code you call: {', '.join(rec['changed'])}")
    try:
        host.move_zones_onto(team, base, host.v55_zones(team), cfg)
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        host.save_record(team.dir / host.MOVES_FILE,
                    {z: "failed-after-publish" for z in host.v55_zones(team) if (team.root / "zwt" / z).is_dir()})
        host.die(f"{step} {change}: moves after the publish failed: {e}; every zone is retried at the next queue-run "
            "pass", 1)
