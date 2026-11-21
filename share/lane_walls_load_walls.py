"""lane_walls_load_walls: lane_walls' load_walls, a Walls built from the lane's facts files.

lane_walls loads this file by path with `host`, a live view of lane_walls' namespace, and binds load_walls on itself;
it reads lane_walls' Walls through host, never by import.
"""
import json
from pathlib import Path
import tomllib


def load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None) -> host.Walls:
    """Build a Walls from the files: team_json (path of team/team.json, or None) for the lanes,
    and <codeteam_home>/zone/zone-docs.json for the zone-docs mapping. A missing or unreadable
    team.json, or one without a "lanes" object, leaves just this lane at its zone: no other
    lane's area, and its own stem for owns_doc. A missing, unreadable or non-object zone-docs.json is {}.
    manifest (path of the team's TOML, or None) gives the top-level `orchestrator_owns` list (S-8),
    read with tomllib; entries are stripped of whitespace and "/", empties dropped, as `owns`. A
    manifest of None, missing, unreadable (a folder too) or bad TOML, an absent key or one that is
    not a list gives (): nothing changes for a team whose manifest does not set it.
    Called explicitly, never at import."""
    zone = str(zone).strip().strip("/")
    owns = tuple(x for x in (str(o).strip().strip("/") for o in owns) if x)
    try:
        lanes = json.loads(Path(team_json).read_text())["lanes"]
        if not isinstance(lanes, dict):
            raise TypeError("lanes is not an object")
    except (OSError, ValueError, KeyError, TypeError):
        lanes = {lane: {"path": zone}}
    try:
        zone_docs = json.loads((Path(codeteam_home) / "zone" / "zone-docs.json").read_text())
        if not isinstance(zone_docs, dict):
            zone_docs = {}
    except (OSError, ValueError):
        zone_docs = {}
    orch = ()
    if manifest is not None:
        try:
            with open(manifest, "rb") as f:
                raw = tomllib.load(f).get("orchestrator_owns")
            if isinstance(raw, list):
                orch = tuple(x for x in (str(o).strip().strip("/") for o in raw) if x)
        except (OSError, ValueError):
            orch = ()
    return host.Walls(lane=lane, zone=zone, owns=owns, lanes=lanes, zone_docs=zone_docs, orchestrator_owns=orch)
