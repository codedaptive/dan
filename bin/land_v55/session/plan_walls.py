from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def plan_walls(t: Team, record: dict, changed: list[str]) -> list[dict]:
    """plan-check's walls findings for request record (its "zone" and "tree").

    On a ccjin team, the top-level validation/jin/ paths among changed (in order, each once) go to land's
    jin_receipts_passing for record's tree; the receipts and tests lists it accepts are not checked (SPEC v5.5 §18
    step 3, "Check receipts"). Every other changed file is checked, in order and each once: a top .jin/ path is never
    a receipt (jin_receipts_passing passes nothing under .jin/), and a validation/jin/ path on a team without ccjin is
    never one either.
    Every checked file goes to land's own G1 walls verdict (g1_outside_walls; the whole list, since a generated file
    crosses only when its input, inside the walls, is in it too), and its verdict alone decides: one "outside-walls"
    row for each file it refuses. Nothing to check: no rows, and g1_outside_walls is not called.
    codeteam-land is loaded at most once, and only when one of the two is called."""
    files = list(dict.fromkeys(changed))
    jin = [f for f in files if f.startswith("validation/jin/")] if host.runs_ccjin(t) else []
    land, accepted = None, set()
    if jin:
        land = host.land_module()
        accepted = land.jin_receipts_passing(record["tree"], jin)
    checked = [f for f in files if f not in accepted]
    if not checked:
        return []
    land = land or host.land_module()
    zone = record["zone"]
    return [{"kind": "outside-walls", "where": f,
             "what": f"Reason: outside-walls {f} changed but is outside zone {zone}'s walls (SPEC v5.5 §18 step 3); "
                     "fix: take it off the request (only ccjin writes under validation/jin/; a change another lane "
                     "owns goes to the orchestrator as one NOTE), then plan-check again"}
            for f in land.g1_outside_walls(land.Team(t.manifest, create=False), record, checked)]
