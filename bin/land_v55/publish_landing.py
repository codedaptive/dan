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
    Published, §9 follows: the findings and slow-tests follow-ups the change fixes are closed, then those of every
    earlier published change whose entry is still in FIXES_FILE (_close_fixes; a failure to close is one stderr line
    and the publish goes on), each other zone it reaches (_reaches) gets a NOTE at its coordinator, and the reviewers after
    publish are asked to read it (ask_review, which never raises); then the zones move. The publish stands when the
    zone moves raise: every zone with a folder is kept in MOVES_FILE for the next queue-run pass, exit 1. `step` is
    the command that published (land-change or land-verdict); it names the move-failure message and is the `by` the
    reset records."""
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
    _close_fixes(team, rec["change_id"])
    for zone in team.zones:
        if zone != rec["zone"] and _reaches(team, rec["changed"], zone):
            team.notify(host.zone_coordinator(team, zone), "NOTE",
                        f"{rec['change_id']} from zone/{rec['zone']} is on {base} at {target}: it changes your code or "
                        f"code you call: {', '.join(rec['changed'])}")
    host.ask_review(team, rec, base, target)
    try:
        host.move_zones_onto(team, base, host.v55_zones(team), cfg)
    except (host.codeteam_jj.JjError, ValueError, OSError) as e:
        host.save_record(team.dir / host.MOVES_FILE,
                    {z: "failed-after-publish" for z in host.v55_zones(team) if (team.root / "zwt" / z).is_dir()})
        host.die(f"{step} {change}: moves after the publish failed: {e}; every zone is retried at the next queue-run "
            "pass", 1)


def _reaches(team: Team, changed: list[str], zone: str) -> bool:
    """Whether a changed path reaches zone for §9's NOTE: a test file (is_test_file with the team's test_globs) only
    when zone owns it (owning_zone, R-39: its own test target reads it); any other path, or one no zone owns, when it
    touches the zone (touches_zone)."""
    for f in changed:
        owner = host.owning_zone(team.zones, f, host.in_scope)
        if host.touches_zone(team.zones, [f], zone) and (
                owner in (None, zone) or not host.is_test_file(f, team.c("test_globs", []))):
            return True
    return False


def _close_fixes(team: Team, change_id: str) -> None:
    """Close the findings and slow-tests follow-ups change_id fixes, then retry each leftover: every other entry in
    FIXES_FILE whose change is published, in the file's order. Each ID closed is printed; a close that fails is one
    stderr line and the next goes on, so the publish, which has happened, never stops here. change_id's own close
    reports OSError and ValueError; a leftover's reports any Exception. Entries of unpublished changes are left."""
    _close_one(team, change_id, (OSError, ValueError))
    for leftover in _leftovers(team, change_id):
        _close_one(team, leftover, Exception)


def _close_one(team: Team, change_id: str,
               errors: type[Exception] | tuple[type[Exception], ...]) -> None:
    """close_fixes for change_id, printing each ID closed; an exception of the `errors` kind is one stderr line."""
    try:
        closed = host.close_fixes(team, change_id)
    except errors as e:
        print(f"findings fixed by {change_id} not closed: {e}", file=host.sys.stderr)
        return
    for fid in closed:
        print(f"closed {fid} (fixed by {change_id})")


def _leftovers(team: Team, change_id: str) -> list[str]:
    """The FIXES_FILE keys other than change_id that a PUBLISHED_FILE row names, in the file's order. The map is read
    under FindingsLock, released before any close; no map: [] and no lock, since FindingsLock's constructor makes the
    findings folder. A map or published log that cannot be read is one stderr line and []: any exception while
    reading or filtering them, such as a file that fails to open, text that is not JSON, a map that is not a JSON
    object, or a published row that is not one."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    try:
        with host.FindingsLock(team):
            fixes = host.json.loads(path.read_text() or "{}")
        published = {row.get("change_id") for row in host.published_rows(team)}
        return [cid for cid in fixes.keys() if cid != change_id and cid in published]
    except Exception as e:
        print(f"published changes' findings not retried: {e}", file=host.sys.stderr)
        return []
