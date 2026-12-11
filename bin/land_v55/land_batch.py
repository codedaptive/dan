from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_batch(team: Team, change_ids: list[str], conflicted: list[str] | None = None,
               zones: dict[str, str] | None = None) -> tuple[Path | None, dict | None]:
    """G6 for a batch (SPEC v5.5 §8): land each approved change on integration in the order given, holding no ZIT lock
    (land_under_zit_lock, which writes the member into LANDING_FILE under its zone's landing-hold lock before the merge
    and takes it back out when it does not land). A member refused there (its approval changed or gone, its zone with no
    squash out, its commit moved before the merge: a host.die) is skipped: it waits for the next batch, with its whole
    landing set when it is in one. A conflicted one goes back to its zone (refuse_conflicted_landing with go_on) with
    integration where it was, and its change ID is appended to `conflicted` when given. Either way the rest go on. After
    each landed member integration's position is recorded and LANDING_FILE holds the record so far, so integration is
    never ahead of base with no record waiting: one landed, the single record ("changed": its own files); more, the
    batch record ({"batch": members, "position", "base", "changed": theirs in order, once, "time"}).

    Each member's zone comes from `zones` ({change_id: zone}, the queue's or a record's) when given, else from the zone
    whose squash out it is now (_member_zone); a member no squash out holds is skipped alone. A member whose zone is in
    a landing set (landing_set, §17) carries "v55_set": the set's name. When a set member is skipped or conflicts, the
    set goes back whole (_set_out): once any of its members had landed, integration is reset once onto the batch's
    base, since a back-out reaches only that far (§11, To before a set), so every landed member comes off and the
    waiting record is removed; the landed members not in the set then land again, in their order, before the later
    members. The set's later members do not land, and each member taken off or left out gets its line, or its
    coordinator's notice (set_left_out). After the last member the change list over base..its position is printed once
    (landing_list, §8 step 2) as the record's "changed"; its caller saves it. Returns integration's folder and it, or
    (None, None) if none stays on."""
    folder, rec, members, base = None, None, [], None
    gone: dict[str, tuple[str, str]] = {}
    queue = list(change_ids)
    while queue:
        change_id = queue.pop(0)
        zone = _member_zone(team, change_id, zones)
        if zone is None:
            print(f"skipped {change_id}: it waits for the next batch")
            continue
        held = host.landing_set(team, zone)
        name = None if held is None else held["name"]
        if name in gone:
            host.set_left_out(team, name, gone[name], change_id, zone)
            continue
        landed = _land_member(team, change_id, zone, name, conflicted)
        if isinstance(landed, str):
            if name is not None:
                gone[name] = (landed, change_id)
                if (again := _set_out(team, folder, name, gone[name], members, base)) is not None:
                    members, rec = [], _save(team, base, [])
                    queue[:0] = again
            continue
        folder, member = landed
        members.append(member)
        if base is None:
            base = host.recorded_positions(team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _save(team, base, members)
    if rec is None:
        return None, None
    return folder, _record(base, members, rec["time"], host.landing_list(team, folder, base, members[-1]["position"]))


def _member_zone(team: Team, change_id: str, zones: dict[str, str] | None) -> str | None:
    """The member's zone: the one `zones` names when given, else the zone whose squash out the change is now
    (zone_for_squash), None when no zone's is."""
    if zones is not None:
        return zones[change_id]
    try:
        return host.zone_for_squash(team, change_id, f"land-change {change_id}")
    except SystemExit:
        return None


def _land_member(team: Team, change_id: str, zone: str, name: str | None,
                 conflicted: list[str] | None) -> tuple[Path, dict] | str:
    """Land one member and print what happened; its folder and member entry ({change_id, commit, zone, position,
    changed: its own commit's files}, "v55_set": `name` for a set member, and on a team that runs ccjin "g6", ccjin's
    proven answer for the squash commit landed, ccjin_proven), or "skipped" or "conflicted"."""
    try:
        folder, current, landing = host.land_under_zit_lock(team, change_id, change_id, zone)
    except SystemExit:
        print(f"skipped {change_id}: it waits for the next batch")
        return "skipped"
    if not landing.landed:
        host.refuse_conflicted_landing(team, change_id, zone, landing, go_on=True)
        if conflicted is not None:
            conflicted.append(change_id)
        return "conflicted"
    host.record_positions(team, {f"refs/heads/{team.integration}": landing.position}, "land-change")
    print(f"landed {change_id} on {team.integration} at {landing.position}")
    if landing.resolved:
        print(f"union-resolved: {', '.join(landing.resolved)}")
    changed = [f for f in host.out(team.repo, "diff", "--name-only", f"{current}^", current).splitlines() if f]
    member = {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position,
              "changed": changed, **({} if name is None else {"v55_set": name})}
    if host.runs_ccjin(team):
        member["g6"] = host.ccjin_proven(team, current, folder)
    return folder, member


def _set_out(team: Team, folder: Path | None, name: str, why: tuple[str, str], members: list[dict],
             base: str | None) -> list[str] | None:
    """Set `name`'s member was skipped or conflicted (`why`: that outcome and its change ID). None when none of the
    set's members had landed. Else integration is reset once onto `base` and its position recorded, each landed set
    member gets its line (set_left_out), and the change IDs of the landed members not in the set are returned, in
    their order, to land again."""
    if why[0] == "skipped":
        print(f"skipped set {name}: it waits whole for the next batch")
    back = [member for member in members if member.get("v55_set") == name]
    if not back:
        return None
    host.record_positions(team, {f"refs/heads/{team.integration}": host.reset_onto(team, folder, base)},
                          "land-change")
    for member in back:
        print(f"off {team.integration}: {member['change_id']} comes off with set {name}")
        host.set_left_out(team, name, why, member["change_id"], member["zone"])
    return [member["change_id"] for member in members if member.get("v55_set") != name]


def _save(team: Team, base: str, members: list[dict]) -> dict | None:
    """Save the waiting record for the members landed so far (replacing the one land_under_zit_lock wrote for the last)
    and return it; with none, LANDING_FILE is removed and None returned."""
    if not members:
        (team.dir / host.LANDING_FILE).unlink(missing_ok=True)
        return None
    rec = _record(base, members, host.now(), list(dict.fromkeys(f for m in members for f in m["changed"])))
    host.save_record(team.dir / host.LANDING_FILE, rec)
    return rec


def _record(base: str, members: list[dict], time: str, changed: list[str]) -> dict:
    """The waiting record for the members landed so far, in today's key order."""
    if len(members) == 1:
        return {**{k: v for k, v in members[0].items() if k != "changed"}, "base": base, "changed": changed,
                "time": time}
    return {"batch": members, "position": members[-1]["position"], "base": base, "changed": changed, "time": time}
