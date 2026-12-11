from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

import posixpath


def plan_walls(t: Team, record: dict, changed: list[str]) -> list[dict]:
    """plan-check's walls findings for request record (its "zone" and "tree").

    On a ccjin team, the top-level validation/jin/ paths among changed (in order, each once) go to land's
    jin_receipts_passing for record's tree; the receipts and tests lists it accepts are not checked (SPEC v5.5 §18
    step 3, "Check receipts"). Every other changed file is checked, in order and each once: a top .jin/ path is never
    a receipt (jin_receipts_passing passes nothing under .jin/), and a validation/jin/ path on a team without ccjin is
    never one either.
    When a checked file is outside the zone's folders or one host.receipt_path accepts, every checked file goes to
    land's own G1 walls verdict (g1_outside_walls; the whole list, since a generated file crosses only when its
    input, inside the walls, is in it too): one "outside-walls" row for each file it refuses. Nothing sent: no rows.
    codeteam-land is loaded at most once, and only when one of the two is called."""
    files = list(dict.fromkeys(changed))
    jin = [f for f in files if f.startswith("validation/jin/")] if host.runs_ccjin(t) else []
    land, accepted = None, set()
    if jin:
        land = host.land_module()
        accepted = land.jin_receipts_passing(record["tree"], jin)
    checked = [f for f in files if f not in accepted]
    dirs = _zone_dirs(t, record["zone"])
    if not any(not _inside(f, dirs) or host.receipt_path(f) for f in checked):
        return []
    land = land or host.land_module()
    zone = record["zone"]
    return [{"kind": "outside-walls", "where": f,
             "what": f"Reason: outside-walls {f} changed but is outside zone {zone}'s walls (SPEC v5.5 §18 step 3); "
                     "fix: take it off the request (only ccjin writes under validation/jin/; a change another lane "
                     "owns goes to the orchestrator as one NOTE), then plan-check again"}
            for f in land.g1_outside_walls(land.Team(t.manifest, create=False), record, checked)]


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
