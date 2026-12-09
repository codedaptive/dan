from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_set(team, a):
    """End a landing set (SPEC v5.5 §17) named in SETS_FILE: {NAME: {"members": [{"zone", "wo"}, ...] in landing
    order, "named": <time>, "squashed": {zone: change_id}, "g4": {}}}. Naming a set exits 2 (CONFLICT) and leaves
    SETS_FILE untouched, since landing sets on ccwuji come with wave B, after the switch. --end takes no members and
    exits 2 for a set SETS_FILE does not name, or while a member zone has a live request record (_live_records);
    otherwise it takes the member zones' live records that carry the set out of it, held ones too
    (release_set_folders), and ends the set (end_set)."""
    host.require_v55("set", team)
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text()) if path.exists() else {}
    if not a.end:
        host.die(f"set {a.name}: landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
    if a.members:
        host.die(f"set {a.name} --end takes no members", host.CONFLICT)
    if a.name not in sets:
        host.die(f"set {a.name}: no such set", host.CONFLICT)
    zones = {member["zone"] for member in sets[a.name]["members"]}
    if _live_records(team, zones):
        host.die(f"set {a.name}: its zones have live requests; "
                 "landing sets on ccwuji come with wave B, after the switch", host.CONFLICT)
    host.release_set_folders(team, a.name, _live_records(team, zones, held=True))
    host.end_set(team, a.name)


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
