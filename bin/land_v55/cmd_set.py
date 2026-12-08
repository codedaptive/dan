from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_set(team, a):
    """Name a landing set, whose members' changes compile only together (SPEC v5.5 §17 step 1), in SETS_FILE:
    {NAME: {"members": [{"zone", "wo"}, ...] in landing order, "named": <time>, "squashed": {zone: change_id}, "g4":
    {}}}, where "squashed" holds each member zone's last squash at naming (its S-2 record, out or already in base;
    a zone with none is left out), so set_published ends the set only on its members' own squashes; naming NAME again
    replaces it, and --end ends it (end_set). At least two members, as ZONE:WO, in distinct v5.5 zones, each in no
    other set, since a zone is in one set at a time; exit 2 (argument error) otherwise. Naming restamps the live
    request records in the member zones, those not landed, retired, joined or held (restamp_set_member: the set, its
    partners, merge_parents and the partners' paths), skipping one that vanishes or is torn as it is read, and never
    moves a folder: its next join puts it on the partner merge. Ending the set, or naming it again without some of its
    zones, first takes those zones' live request records that carry the set out of it, held ones too, before SETS_FILE
    changes, so a jj failure leaves it as it was and a rerun releases them (release_set_folders: the request's
    committed work is rebased off the partner commits onto its zone side, a partner merge in the folder goes onto the
    request's own side, its edits with it, and the record loses the set keys; a folder whose work is already
    conflicted, which is then not moved, or whose committed work or edits conflict off the partner merge, is left
    stamped with the set's name, named on stdout). Under ccwuji history naming
    exits 2, and --end exits 2 while a member zone has a live request record (_live_records), since landing sets on
    ccwuji come with wave B, after the switch; SETS_FILE is then untouched."""
    host.require_v55("set", team)
    ccwuji = host.codeteam_jj.history() == "ccwuji"
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text()) if path.exists() else {}
    if a.end:
        if a.members:
            host.die(f"set {a.name} --end takes no members", host.CONFLICT)
        if a.name not in sets:
            host.die(f"set {a.name}: no such set", host.CONFLICT)
        if ccwuji and _live_records(team, _zones(sets[a.name]["members"])):
            host.die(f"set {a.name}: its zones have live requests; "
                     "landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
        host.release_set_folders(team, a.name, _live_records(team, _zones(sets[a.name]["members"]), held=True))
        host.end_set(team, a.name)
        return
    if ccwuji:
        host.die(f"set {a.name}: landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
    members = [_member(arg) for arg in a.members]
    _check_zones(team, a.name, [member["zone"] for member in members], sets)
    departed = _zones(sets[a.name]["members"]) - _zones(members) if a.name in sets else set()
    host.release_set_folders(team, a.name, _live_records(team, departed, held=True))
    sets[a.name] = {"members": members, "named": host.now(), "squashed": _squashed(team, members), "g4": {}}
    host.save_record(path, sets)
    print(f"set {a.name}: {' '.join(a.members)}")
    _restamp(team, a.name, _zones(members))


def _zones(members: list[dict]) -> set[str]:
    """The zones of a set's members."""
    return {member["zone"] for member in members}


def _squashed(team: Team, members: list[dict]) -> dict[str, str]:
    """{zone: change_id} of each member zone whose S-2 squash record names a change: the zone's last squash, whether
    still out or already in base (squash_out answers None once a batch has moved base). A withdrawn squash clears its
    S-2 record, so its zone has no entry here."""
    recorded = {member["zone"]: host.codeteam_jj.squash_recorded(team.repo, f"zone/{member['zone']}")
                for member in members}
    return {zone: change for zone, change in recorded.items() if change is not None}


def _restamp(team: Team, name: str, zones: set[str]) -> None:
    """Restamp the live request records in the member zones (_live_records, restamp_set_member). One line for each
    record it changes. The folder itself stays where it is until its lead joins."""
    records = _live_records(team, zones)
    if not records:
        return
    cfg = host.jj_config(team)
    with host.jj_failures(f"set {name}"):
        for rec in records:
            if host.restamp_set_member(team, rec, cfg):
                print(f"set {name}: {rec['wo']} restamped; it goes on the partner merge at its next join")


def _live_records(team: Team, zones: set[str], held: bool = False) -> list[dict]:
    """The live request records in the zones: each record under wo/*.json, but the landed and retired ones, that has a
    "workspace" and is not joined, nor held unless held is True (the release takes held ones too). A record that
    vanishes or is torn as it is read (joined or retired since the glob, or being written) is skipped."""
    records = [_read_record(f) for f in sorted((team.dir / "wo").glob("*.json"))
               if not f.name.endswith((".landed.json", ".retired.json"))]
    return [rec for rec in records if rec is not None and rec.get("zone") in zones and "workspace" in rec
            and not rec.get("joined") and (held or not rec.get("held"))]


def _read_record(f: Path) -> dict | None:
    """The request record at f, or None when it is gone (joined or retired since the glob) or torn (being written)."""
    try:
        return host.json.loads(f.read_text())
    except (FileNotFoundError, ValueError):
        return None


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
