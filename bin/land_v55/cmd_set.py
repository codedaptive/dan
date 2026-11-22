from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_set(team, a):
    """Name a landing set, whose members' changes compile only together (SPEC v5.5 §17 step 1), in SETS_FILE:
    {NAME: {"members": [{"zone", "wo"}, ...] in landing order, "named": <time>, "g4": {}}}; naming NAME again
    replaces it, and --end removes it. At least two members, as ZONE:WO, in distinct v5.5 zones, each in no other
    set, since a zone is in one set at a time; exit 2 (argument error) otherwise."""
    host.require_v55("set", team)
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text()) if path.exists() else {}
    if a.end:
        if a.members:
            host.die(f"set {a.name} --end takes no members", host.CONFLICT)
        if a.name not in sets:
            host.die(f"set {a.name}: no such set", host.CONFLICT)
        del sets[a.name]
        host.save_record(path, sets)
        print(f"set {a.name}: ended")
        return
    members = [_member(arg) for arg in a.members]
    _check_zones(team, a.name, [member["zone"] for member in members], sets)
    sets[a.name] = {"members": members, "named": host.now(), "g4": {}}
    host.save_record(path, sets)
    print(f"set {a.name}: {' '.join(a.members)}")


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
