from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def closed_folders(team: Team, zones: list[str]) -> dict[str, set[str]]:
    """{"zone/<z>": workspace names} for move_zones' closed: the live work order records (team.dir/wo/*.json, not
    *.landed.json or *.retired.json) of a zone in zones that name a workspace, have joined, and hold no uncommitted
    work. Only zones with at least one such name appear. A record that vanishes or is torn as it is read is skipped,
    as remove_joined skips it, so its workspace is not named."""
    closed: dict[str, set[str]] = {}
    for path in sorted((team.dir / "wo").glob("*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        try:
            rec = host.json.loads(path.read_text())
        except (FileNotFoundError, ValueError):
            continue
        if rec.get("zone") in zones and "workspace" in rec and "joined" in rec and host.uncommitted(rec) == "":
            closed.setdefault(f"zone/{rec['zone']}", set()).add(rec["workspace"])
    return closed
