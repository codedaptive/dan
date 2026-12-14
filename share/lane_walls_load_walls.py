"""lane_walls_load_walls: lane_walls' load_walls, a Walls built from the lane's facts files.

lane_walls loads this file by path with `host`, a live view of lane_walls' namespace, and binds load_walls on itself;
it reads lane_walls' Walls through host, never by import.
"""
import json
import os
from pathlib import Path
from dan.manifest import reader


def load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None) -> host.Walls:
    """Build a Walls from the files: team_json (path of team/team.json, or None) for the lanes,
    and <codeteam_home>/zone/zone-docs.json for the zone-docs mapping. A missing or unreadable
    team.json, or one without a "lanes" object, leaves just this lane at its zone: no other
    lane's area, and its own stem for owns_doc. A missing, unreadable or non-object zone-docs.json is {}.
    manifest (path of the team's TOML, or None) gives the top-level `orchestrator_owns` list (S-8)
    and the top-level `lane_shared` list (paths any lane may edit), both from one tomllib read;
    entries are stripped of whitespace and "/", empties dropped, as `owns`. A manifest of None,
    missing, unreadable (a folder too) or bad TOML gives () for both; an absent key or one that is
    not a list gives () for that key alone: nothing changes for a team whose manifest does not set it.
    The three paths are read with ~ expanded. Called explicitly, never at import."""
    zone = str(zone).strip().strip("/")
    owns = tuple(x for x in (str(o).strip().strip("/") for o in owns) if x)
    try:
        lanes = json.loads(Path(os.path.expanduser(team_json)).read_text())["lanes"]
        if not isinstance(lanes, dict):
            raise TypeError("lanes is not an object")
    except (OSError, ValueError, KeyError, TypeError):
        lanes = {lane: {"path": zone}}
    try:
        zone_docs = json.loads((Path(os.path.expanduser(codeteam_home)) / "zone" / "zone-docs.json").read_text())
        if not isinstance(zone_docs, dict):
            zone_docs = {}
    except (OSError, ValueError):
        zone_docs = {}
    top = {}
    if manifest is not None:
        try:
            with open(os.path.expanduser(manifest), "rb") as f:
                top = reader.loads(f.read())
        except (OSError, ValueError):
            top = {}
    orch, shared = (tuple(x for x in (str(o).strip().strip("/") for o in raw) if x) if isinstance(raw, list) else ()
                    for raw in (top.get("orchestrator_owns"), top.get("lane_shared")))
    return host.Walls(lane=lane, zone=zone, owns=owns, lanes=lanes, zone_docs=zone_docs,
                      orchestrator_owns=orch, lane_shared=shared)
