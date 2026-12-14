"""Read team ownership facts once per invocation."""
import json
from pathlib import Path
from dan.paths.walls import Walls


def load_walls(*, read_text, read_manifest, expand, lane, zone, owns, team_json, codeteam_home, manifest=None) -> Walls:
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
    owns = _clean(owns)
    try:
        lanes = json.loads(read_text(Path(expand(team_json))))["lanes"]
        if not isinstance(lanes, dict):
            raise TypeError("lanes is not an object")
    except (OSError, ValueError, KeyError, TypeError):
        lanes = {lane: {"path": zone}}
    try:
        zone_docs = json.loads(read_text(Path(expand(codeteam_home)) / "zone" / "zone-docs.json"))
        if not isinstance(zone_docs, dict):
            zone_docs = {}
    except (OSError, ValueError):
        zone_docs = {}
    top = {}
    if manifest is not None:
        try:
            top = read_manifest(expand(manifest))
        except (OSError, ValueError):
            top = {}
    orch, shared = (_clean(raw) if isinstance(raw, list) else ()
                    for raw in (top.get("orchestrator_owns"), top.get("lane_shared")))
    return Walls(lane=lane, zone=zone, owns=owns, lanes=lanes, zone_docs=zone_docs,
                      orchestrator_owns=orch, lane_shared=shared)


def _clean(entries) -> tuple[str, ...]:
    """Each entry as text, without surrounding whitespace or slashes; empties dropped."""
    return tuple(s for s in (str(x).strip().strip("/") for x in entries) if s)


def lane_own_owns(read_text, team_json, lane, fallback):
    try:
        owns = json.loads(read_text(team_json))["lanes"][lane]["owns"]
    except (TypeError, OSError, ValueError, KeyError):
        return _clean(fallback)
    if owns is None:
        return ()
    return _clean(owns) if isinstance(owns, list) else _clean(fallback)
