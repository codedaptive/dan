from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

import posixpath

RECEIPTS = "validation/jin/"


def plan_walls(t: Team, record: dict, changed: list[str]) -> tuple[list[dict], set[str]]:
    """plan-check's walls findings for request record (its "zone" and "tree"), and the receipts ccjin proves.

    When a changed file is outside the zone's folders, or on a ccjin team under validation/jin/, every changed file
    goes to land's own G1 walls verdict (g1_outside_walls, SPEC v5.5 §18 step 3; the whole list, since a generated
    file crosses only when its input, inside the walls, is in it too): one "outside-walls" row for each file it
    refuses, in changed order. The receipts are the validation/jin/ files jin_receipts_passing proves, read in the
    record's tree. Nothing sent: no rows, no receipts, and codeteam-land is not loaded."""
    dirs = _zone_dirs(t, record["zone"])
    jin_paths = [f for f in changed if f.startswith(RECEIPTS)] if host.runs_ccjin(t) else []
    sent = [f for f in dict.fromkeys(changed) if f in jin_paths or not _inside(f, dirs)]
    if not sent:
        return [], set()
    land = host.land_module()
    zone = record["zone"]
    rows = [{"kind": "outside-walls", "where": f,
             "what": f"Reason: outside-walls {f} changed but is outside zone {zone}'s walls (SPEC v5.5 §18 step 3); "
                     "fix: take it off the request (only ccjin writes under validation/jin/; a change another lane "
                     "owns goes to the orchestrator as one NOTE), then plan-check again"}
            for f in land.g1_outside_walls(land.Team(t.manifest, create=False), record, changed)]
    return rows, land.jin_receipts_passing(record["tree"], jin_paths) if jin_paths else set()


def _zone_dirs(t: Team, zone: str) -> list[str] | None:
    """The zone's folders by land's rule (Team._zones in bin/land_v55/core/shared/team.py), or None when no lane is
    named zone; a glob lane is never matched, so its zone's files are all sent on. Not share/lane_walls.refused_by:
    for a whole-repo lane (path ".", with owns) lane_walls lets through any path no other lane owns, while land's zone
    is its owns only, and this pre-filter must send on every file land can refuse."""
    for lane in t.m.get("lanes") or []:
        if "glob" in lane:
            continue
        path = lane.get("path", ".").strip("/") or "."
        if (lane.get("name") or posixpath.basename(path)) != zone:
            continue
        owns = [o.strip("/") for o in lane.get("owns", [])]
        return owns if path == "." and owns else [path] + [o for o in owns if o != path]
    return None


def _inside(path: str, dirs: list[str] | None) -> bool:
    """Whether path is inside one of dirs by the walls' path-match rule (share/lane_path_matches.py)."""
    if dirs is None:
        return False
    share = str(host.TOOL_DIR / "share")
    if share not in host.sys.path:
        host.sys.path.append(share)
    from lane_path_matches import path_matches
    return any(d in (".", "") or path_matches(path, d) for d in dirs)
