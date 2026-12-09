from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_batch(team: Team, change_ids: list[str], cfg: Path, conflicted: list[str] | None = None,
               zones: dict[str, str] | None = None) -> tuple[Path | None, dict | None]:
    """G6 for a batch (SPEC v5.5 §8): land each approved change on integration in the order given, holding no ZIT lock
    (land_under_zit_lock, which writes the member into LANDING_FILE under its zone's landing-hold lock before the merge
    and takes it back out when it does not land). A member refused there (its approval changed or gone, its zone with no
    squash out, its commit moved before the merge: a host.die) is skipped: it waits for the next batch. A conflicted one
    goes back to its zone (refuse_conflicted_landing with go_on) with integration where it was, and its change ID is
    appended to `conflicted` when given. Either way the rest go on. After each landed member integration's position is
    recorded and LANDING_FILE holds the record so far, so integration is never ahead of base with no record waiting:
    one landed, the single record ("changed": its own files); more, the batch record ({"batch": members, "position",
    "base", "changed": theirs in order, once, "time"}).

    Each member's zone comes from `zones` ({change_id: zone}, the queue's or a record's) when given, else from the zone
    whose squash out it is now (_member_zone); a member no squash out holds is skipped. A member whose zone a landing
    set holds refuses the batch (zone_set, §17: exit 2). After the last member the change list over base..its position
    is printed once (landing_list, §8 step 2) as the record's "changed"; its caller saves it. Returns integration's
    folder and it, or (None, None) if none stays on."""
    folder, rec, members, base = None, None, [], None
    for change_id in change_ids:
        zone = _member_zone(team, change_id, zones, cfg)
        if zone is None:
            print(f"skipped {change_id}: it waits for the next batch")
            continue
        host.zone_set(team, zone)
        landed = _land_member(team, change_id, zone, cfg, conflicted)
        if landed is None:
            continue
        folder, member = landed
        members.append(member)
        if base is None:
            base = host.recorded_positions(team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _save(team, base, members)
    if rec is None:
        return None, None
    return folder, _record(base, members, rec["time"], host.landing_list(team, folder, base, members[-1]["position"]))


def _member_zone(team: Team, change_id: str, zones: dict[str, str] | None, cfg: Path) -> str | None:
    """The member's zone: the one `zones` names when given, else the zone whose squash out the change is now
    (zone_for_squash), None when no zone's is."""
    if zones is not None:
        return zones[change_id]
    try:
        return host.zone_for_squash(team, change_id, cfg, f"land-change {change_id}")
    except SystemExit:
        return None


def _land_member(team: Team, change_id: str, zone: str, cfg: Path,
                 conflicted: list[str] | None) -> tuple[Path, dict] | None:
    """Land one member and print what happened; its folder and member entry ({change_id, commit, zone, position,
    changed: its own commit's files}, and on a team that runs ccjin "g6", ccjin's proven answer for the squash commit
    landed, ccjin_proven), or None when it was skipped or conflicted."""
    try:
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
    member = {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position,
              "changed": changed}
    if host.runs_ccjin(team):
        member["g6"] = host.ccjin_proven(team, current, folder)
    return folder, member


def _save(team: Team, base: str, members: list[dict]) -> dict:
    """Save the waiting record for the members landed so far (replacing the one land_under_zit_lock wrote for the last)
    and return it."""
    rec = _record(base, members, host.now(), list(dict.fromkeys(f for m in members for f in m["changed"])))
    host.save_record(team.dir / host.LANDING_FILE, rec)
    return rec


def _record(base: str, members: list[dict], time: str, changed: list[str]) -> dict:
    """The waiting record for the members landed so far, in today's key order."""
    if len(members) == 1:
        return {**{k: v for k, v in members[0].items() if k != "changed"}, "base": base, "changed": changed,
                "time": time}
    return {"batch": members, "position": members[-1]["position"], "base": base, "changed": changed, "time": time}
