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
    has a change list, even when the one below fails.

    A member whose zone is in a landing set (zone_set, §17) carries "v55_set": the set's name. When a set member is
    skipped or conflicts, the set's members landed so far come off integration (reset_integration onto each one's
    predecessor, newest first, ending where integration was recorded before the set's first member) and out of the
    waiting record (LANDING_FILE rewritten, or removed when no member remains), and its members later in the order do
    not land. Skipped: the set waits whole for the next batch, and nobody is told. Conflicted: each other member goes
    back to its zone's coordinator, told it comes back with its set. The rest of the batch goes on.

    After the last member the change list over base..its position is printed once (landing_list, §8 step 2) and is
    the returned record's "changed"; that record is not saved again here: its caller saves it. Returns the
    integration folder and that record, or (None, None) when nothing stays landed."""
    folder, rec, members, base = None, None, [], None
    origins: dict[str, str | None] = {}
    gone: dict[str, tuple[str, str]] = {}
    for change_id in change_ids:
        zone = _zone(team, change_id, cfg)
        if zone is None:
            continue
        name = _set_name(team, zone)
        if name in gone:
            _left_out(team, name, gone[name], change_id, zone)
            continue
        origins[change_id] = _origin(team, name, members)
        landed = _land_member(team, change_id, zone, name, cfg, conflicted)
        if isinstance(landed, str):
            if name is not None:
                gone[name] = (landed, change_id)
                kept = _set_back(team, folder, name, gone[name], members, origins, cfg)
                if kept is not None:
                    members, rec = kept, _save(team, base, kept)
            continue
        folder, member = landed
        members.append(member)
        if base is None:
            base = host.recorded_positions(team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.m.get('base', 'main')}"]
        rec = _save(team, base, members)
    if rec is None:
        return None, None
    return folder, _record(base, members, rec["time"], host.landing_list(team, folder, base, members[-1]["position"]))


def _zone(team: Team, change_id: str, cfg: Path) -> str | None:
    """The zone whose squash out the change is, or None (printed as skipped) when no zone's is."""
    try:
        return host.zone_for_squash(team, change_id, cfg, f"land-change {change_id}")
    except SystemExit:
        print(f"skipped {change_id}: it waits for the next batch")
        return None


def _set_name(team: Team, zone: str) -> str | None:
    """The name of the landing set holding the zone, or None."""
    held = host.zone_set(team, zone)
    return None if held is None else held["name"]


def _origin(team: Team, name: str | None, members: list[dict]) -> str | None:
    """Where integration stands before a set member lands (None for a member of no set): the previous member's
    position, or, before the batch's first, integration's recorded position."""
    if name is None:
        return None
    return members[-1]["position"] if members else host.recorded_positions(
        team.dir / host.POSITIONS_FILE)[f"refs/heads/{team.integration}"]


def _land_member(team: Team, change_id: str, zone: str, name: str | None, cfg: Path,
                 conflicted: list[str] | None) -> tuple[Path, dict] | str:
    """Land one member and print what happened; its folder and member entry ({change_id, commit, zone, position,
    changed: the files its own commit changes}, and "v55_set": `name` for a set member), or "skipped" or
    "conflicted"."""
    try:
        folder, current, landing = host.land_under_zit_lock(team, change_id, change_id, zone, cfg)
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
    return folder, {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position,
                    "changed": changed, **({} if name is None else {"v55_set": name})}


def _set_back(team: Team, folder: Path | None, name: str, why: tuple[str, str], members: list[dict],
              origins: dict[str, str | None], cfg: Path) -> list[dict] | None:
    """A set member was skipped or conflicted (`why`: that outcome and its change ID). The set's landed members come
    off integration, newest first, and its position is recorded; returns the members kept, or None when none of the
    set had landed."""
    if why[0] == "skipped":
        print(f"skipped set {name}: it waits whole for the next batch")
    back = [member for member in members if member.get("v55_set") == name]
    if not back:
        return None
    positions = [host.codeteam_jj.reset_integration(folder, team.integration, origins[member["change_id"]], config=cfg)
                 for member in reversed(back)]
    host.record_positions(team, {f"refs/heads/{team.integration}": positions[-1]}, "land-change")
    for member in back:
        _left_out(team, name, why, member["change_id"], member["zone"])
    return [member for member in members if member.get("v55_set") != name]


def _left_out(team: Team, name: str, why: tuple[str, str], change_id: str, zone: str) -> None:
    """A set member kept off integration by another member: when that one conflicted, its zone's coordinator is told
    it comes back with its set, and a line says so; when that one was skipped, nothing (the set waits whole)."""
    if why[0] != "conflicted":
        return
    team.notify(host.zone_coordinator(team, zone), "REQUEST",
                f"{change_id} comes back with its set {name}: {why[1]} conflicted on {team.integration}; the set "
                f"lands again whole once {why[1]} is squashed and approved again")
    print(f"back with set {name}: {change_id} back to zone/{zone}")


def _save(team: Team, base: str, members: list[dict]) -> dict | None:
    """Save the waiting record for the members landed so far and return it; with none, LANDING_FILE is removed."""
    if not members:
        (team.dir / host.LANDING_FILE).unlink()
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
