from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_batch(team: Team, change_ids: list[str], cfg: Path,
               conflicted: list[str] | None = None) -> tuple[Path | None, dict | None]:
    """G6 for a batch (SPEC v5.5 §8): land each approved change on integration in the order given, each under its
    zone's ZIT lock (land_under_zit_lock). A member refused there (its zone's ZIT lock held, its approval changed, no
    longer its zone's squash out: a host.die) is skipped and waits for the next batch; a conflicted one goes back to
    its zone (refuse_conflicted_landing with go_on) with integration where it was, and its change ID is appended to
    `conflicted` when given. After each landed member integration's position is recorded and LANDING_FILE holds the
    record so far, so integration is never ahead of base with no record waiting: one landed, today's single record,
    its "changed" that member's own files; two or more, the batch record ({"batch": members, "position", "base",
    "changed", "time"}), its "changed" the members' own files in member order, each once. So a waiting record always
    has a change list, even when the one below fails. After the last member the change list over base..its position
    is printed once (landing_list, §8 step 2) and is the returned record's "changed"; that record is not saved again
    here: its caller saves it. Returns the
    integration folder and that record, or (None, None) when nothing landed (and nothing was written)."""
    folder, rec, members, base = None, None, [], None
    for change_id in change_ids:
        landed = _land_member(team, change_id, cfg, conflicted)
        if landed is None:
            continue
        folder, member = landed
        members.append(member)
        if base is None:
            base = host.recorded_positions(team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _record(base, members, host.now(), list(dict.fromkeys(f for m in members for f in m["changed"])))
        host.save_record(team.dir / host.LANDING_FILE, rec)
    if rec is None:
        return None, None
    return folder, _record(base, members, rec["time"], host.landing_list(team, folder, base, members[-1]["position"]))


def _land_member(team: Team, change_id: str, cfg: Path, conflicted: list[str] | None) -> tuple[Path, dict] | None:
    """Land one member and print what happened; its folder and member entry ({change_id, commit, zone, position,
    changed: the files its own commit changes}), or None when it was skipped or conflicted."""
    try:
        zone = next((z for z in host.v55_zones(team)
                     if (team.root / "zwt" / z).is_dir() and host.zone_squash(team, z, cfg) == change_id), None)
        if zone is None:
            host.die(f"land-change {change_id}: no zone's squash record holds {change_id}")
        folder, current, landing = host.land_under_zit_lock(team, change_id, change_id, zone, cfg)
    except SystemExit:
        print(f"skipped {change_id}: it waits for the next batch")
        return None
    if not landing.landed:
        host.refuse_conflicted_landing(team, change_id, zone, landing, go_on=True)
        if conflicted is not None:
            conflicted.append(change_id)
        return None
    host.record_positions(team, {f"refs/heads/{team.integration}": landing.position}, "land-change")
    print(f"landed {change_id} on {team.integration} at {landing.position}")
    if landing.resolved:
        print(f"union-resolved: {', '.join(landing.resolved)}")
    changed = [f for f in host.out(team.repo, "diff", "--name-only", f"{current}^", current).splitlines() if f]
    return folder, {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position,
                    "changed": changed}


def _record(base: str, members: list[dict], time: str, changed: list[str]) -> dict:
    """The waiting record for the members landed so far, in today's key order."""
    if len(members) == 1:
        return {**{k: v for k, v in members[0].items() if k != "changed"}, "base": base, "changed": changed,
                "time": time}
    return {"batch": members, "position": members[-1]["position"], "base": base, "changed": changed, "time": time}
