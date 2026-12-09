from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def land_batch(team: Team, change_ids: list[str], cfg: Path, conflicted: list[str] | None = None,
               zones: dict[str, str] | None = None) -> tuple[Path | None, dict | None]:
    """G6 for a batch (SPEC v5.5 §8): land each approved change on integration in the order given, holding no ZIT lock
    (land_under_zit_lock, which writes the member into LANDING_FILE under its zone's landing-hold lock before the merge
    and takes it back out when it does not land). A member refused there (its approval changed or gone, its zone with no
    squash out, its commit moved before the merge: a host.die) is skipped: it alone (its landing set, when it is in one)
    waits for the next batch. A conflicted one goes back to its zone (refuse_conflicted_landing with go_on) with
    integration where it was, and its change ID is appended to `conflicted` when given. Either way the rest go on. After
    each landed member integration's position is recorded and LANDING_FILE holds the record so far, so integration is
    never ahead of base with no record waiting: one landed, the single record ("changed": its own files); more, the
    batch record ({"batch": members, "position", "base", "changed": theirs in order, once, "time"}).

    A member whose zone is in a landing set (zone_set, §17) carries "v55_set": the set's name. Each member's zone and
    set come from member_set: from `zones` ({change_id: zone}, the queue's or a record's) when given, so one withdrawn
    after queueing is still known as its set's member; else from the zone whose squash out it is now, and a member no
    squash out holds is skipped alone. When a set member is skipped or conflicts, its set's landed members come off
    integration (_take_off) and out of the waiting record (rewritten, or removed when empty); under history "ccwuji"
    every landed member comes off with them, and the members not in the set land again here, in their order, before
    the later members. Skipped: the set waits whole for the next batch, nobody is told, and each of its members taken
    off or later gets a line saying so. Conflicted: its later members do not land; each other one goes to its zone's
    coordinator, told it comes back with its set. After the last member the change list over base..its position is
    printed once (landing_list, §8 step 2) as the record's "changed"; its caller saves it. Returns integration's
    folder and it, or (None, None) if none stays on."""
    folder, rec, members, base = None, None, [], None
    origins: dict[str, str | None] = {}
    gone: dict[str, tuple[str, str]] = {}
    queue = list(change_ids)
    while queue:
        change_id = queue.pop(0)
        zone, name = host.member_set(team, change_id, zones, cfg)
        if zone is None:
            print(f"skipped {change_id}: it waits for the next batch")
            continue
        if name in gone:
            _left_out(team, name, gone[name], change_id, zone)
            continue
        origins[change_id] = _origin(team, name, members)
        landed = _land_member(team, change_id, zone, name, cfg, conflicted)
        if isinstance(landed, str):
            members, rec, again = _set_out(team, folder, name, (landed, change_id), gone, members, rec, base, origins,
                                           cfg)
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
    changed: its own commit's files}, "v55_set": `name` for a set member, and on a team that runs ccjin "g6", ccjin's
    proven answer for the squash commit landed, ccjin_proven), or "skipped" or "conflicted"."""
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
    member = {"change_id": change_id, "commit": current, "zone": zone, "position": landing.position,
              "changed": changed, **({} if name is None else {"v55_set": name})}
    if host.runs_ccjin(team):
        member["g6"] = host.ccjin_proven(team, current, folder)
    return folder, member


def _set_out(team: Team, folder: Path | None, name: str | None, why: tuple[str, str], gone: dict, members: list[dict],
             rec: dict | None, base: str | None, origins: dict, cfg: Path) -> tuple[list[dict], dict | None, list[str]]:
    """A member skipped or conflicted (`why`): in a set, the set goes in `gone` and its landed members come off
    (_set_back). Returns the members and waiting record that remain (as given for no set, or a set with none landed)
    and the change IDs to land again."""
    if name is not None:
        gone[name] = why
        if (off := _set_back(team, folder, name, why, members, origins, base, cfg)) is not None:
            return off[0], _save(team, base, off[0]), off[1]
    return members, rec, []


def _set_back(team: Team, folder: Path | None, name: str, why: tuple[str, str], members: list[dict],
              origins: dict[str, str | None], base: str, cfg: Path) -> tuple[list[dict], list[str]] | None:
    """A set member was skipped or conflicted (`why`: that outcome and its change ID). The set's landed members come
    off integration (_take_off) and each gets its line or notice; returns _take_off's members kept and change
    IDs to land again, or None when none had landed."""
    if why[0] == "skipped":
        print(f"skipped set {name}: it waits whole for the next batch")
    back = [member for member in members if member.get("v55_set") == name]
    if not back:
        return None
    off = _take_off(team, folder, name, members, origins, base, cfg)
    for member in back:
        if why[0] == "skipped":
            print(f"off {team.integration}: {member['change_id']} comes off with set {name}; "
                  "it waits for the next batch")
        else:
            _left_out(team, name, why, member["change_id"], member["zone"])
    return off


def _take_off(team: Team, folder: Path, name: str, members: list[dict], origins: dict[str, str | None],
              base: str, cfg: Path) -> tuple[list[dict], list[str]]:
    """Take set `name`'s landed members (in `members`, the batch's landed members in order) off integration and record
    integration's position; returns the members kept and the change IDs to land again. Under jj, integration is reset
    onto each set member's predecessor (`origins`), newest first; the other members stay, and none lands again. Under
    history "ccwuji" a back-out reaches only the batch's base (SPEC v5.5 §11, To before a set), so integration is reset
    once onto `base`: no member stays, and the members not in the set are returned, in their order, to land again
    through G6."""
    others = [member for member in members if member.get("v55_set") != name]
    if host.codeteam_jj.history() == "ccwuji":
        position = host.reset_onto(team, folder, base, cfg)
        kept, again = [], [member["change_id"] for member in others]
    else:
        back = [member for member in members if member.get("v55_set") == name]
        position = [host.reset_onto(team, folder, origins[member["change_id"]], cfg) for member in reversed(back)][-1]
        kept, again = others, []
    host.record_positions(team, {f"refs/heads/{team.integration}": position}, "land-change")
    return kept, again


def _left_out(team: Team, name: str, why: tuple[str, str], change_id: str, zone: str) -> None:
    """A set member kept off integration by another member (`why`): when that one was skipped, a "held" line; when it
    conflicted, its zone's coordinator is told it comes back with its set, and a line says so."""
    if why[0] == "skipped":
        print(f"held {change_id}: {why[1]} was skipped; it waits for the next batch")
        return
    team.notify(host.zone_coordinator(team, zone), "REQUEST",
                f"{change_id} comes back with its set {name}: {why[1]} conflicted on {team.integration}; the set "
                f"lands again whole once {why[1]} is squashed and approved again")
    print(f"back with set {name}: {change_id} back to zone/{zone}")


def _save(team: Team, base: str, members: list[dict]) -> dict | None:
    """Save the waiting record for the members landed so far (replacing the one land_under_zit_lock wrote for the last)
    and return it; with none, LANDING_FILE is removed."""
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
