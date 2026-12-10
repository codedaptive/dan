from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_set(team, a):
    """Name a landing set, whose members' changes compile only together (SPEC v5.5 §17 step 1), in SETS_FILE:
    {NAME: {"members": [{"zone", "wo"}, ...] in landing order, "named": <time>, "squashed": {zone: change_id}, "g4":
    {}}}, where "squashed" holds each member zone's last squash at naming (its S-2 record, out or already in base;
    a zone with none is left out); naming NAME again replaces it, and --end ends it (end_set). At least two members,
    as ZONE:WO, in distinct v5.5 zones, each in no other set, since a zone is in one set at a time; exit 2 (CONFLICT)
    otherwise, SETS_FILE untouched. Naming moves
    no folder: a member's request gets its partners at its cut (wo-cut --with). --end takes no members and exits 2 for
    a set SETS_FILE does not name. Ending the set, or naming it again without some of its zones, takes those zones'
    live request records off their partners, held ones too, before SETS_FILE changes (release_set_folders); when a
    release conflicts, that request keeps its partners, the set is still ended or named, and the command exits 3
    naming the requests (§17 step 8)."""
    host.require_v55("set", team)
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text()) if path.exists() else {}
    if a.end:
        if a.members:
            host.die(f"set {a.name} --end takes no members", host.CONFLICT)
        if a.name not in sets:
            host.die(f"set {a.name}: no such set", host.CONFLICT)
        kept = host.release_set_folders(team, a.name,
                                        host.set_live_records(team, _zones(sets[a.name]["members"]), held=True))
        host.end_set(team, a.name)
        _exit_on_kept(a.name, kept)
        return
    members = [_member(arg) for arg in a.members]
    _check_zones(team, a.name, [member["zone"] for member in members], sets)
    departed = _zones(sets[a.name]["members"]) - _zones(members) if a.name in sets else set()
    kept = host.release_set_folders(team, a.name, host.set_live_records(team, departed, held=True))
    sets[a.name] = {"members": members, "named": host.now(), "squashed": _squashed(team, members), "g4": {}}
    host.save_record(path, sets)
    print(f"set {a.name}: {' '.join(a.members)}")
    _exit_on_kept(a.name, kept)


def _exit_on_kept(name: str, kept: list[dict]) -> None:
    """Exit 3 naming the requests whose release from their partners conflicted, if any."""
    if kept:
        host.die(f"set {name}: {', '.join(rec['wo'] for rec in kept)} keep their partners: "
                 "their release conflicts; resolve it in their folders", 3)


def _zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def _squashed(team: Team, members: list[dict]) -> dict[str, str]:
    """{zone: change_id} of each member zone whose S-2 squash record names a change: the zone's last squash, whether
    still out or already in base (squash_out answers None once a batch has moved base). A withdrawn squash clears its
    S-2 record, so its zone has no entry here."""
    recorded = {member["zone"]: host.codeteam_jj.squash_recorded(team.repo, f"zone/{member['zone']}")
                for member in members}
    return {zone: change for zone, change in recorded.items() if change}


def _member(arg: str) -> dict:
    """One ZONE:WO argument as {"zone", "wo"}."""
    zone, _, wo = arg.partition(":")
    if not zone or not wo:
        host.die(f"set: {arg!r} is not ZONE:WO", host.CONFLICT)
    return {"zone": zone, "wo": wo}


def _check_zones(team: Team, name: str, zones: list[str], sets: dict) -> None:
    """Die unless the zones are at least two, distinct, the team's v5.5 zones, and in no set but this one (exit 2)."""
    if len(zones) < 2:
        host.die(f"set {name}: a set needs at least two members, as ZONE:WO", host.CONFLICT)
    if len(set(zones)) < len(zones):
        host.die(f"set {name}: each member must be a different zone", host.CONFLICT)
    unknown = [zone for zone in zones if zone not in host.v55_zones(team)]
    if unknown:
        host.die(f"set {name}: not a zone of this team: {', '.join(unknown)}", host.CONFLICT)
    for other, record in sets.items():
        taken = sorted(set(zones) & {member["zone"] for member in record["members"]})
        if other != name and taken:
            host.die(f"set {name}: {', '.join(taken)} already in set {other}; end it first", host.CONFLICT)
