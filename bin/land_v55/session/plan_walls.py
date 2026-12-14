from __future__ import annotations

host: object


def plan_walls(t: Team, record: dict, changed: list[str]) -> list[dict]:
    """Return one outside-walls finding per changed file that land's G1 refuses.

    On ccjin teams, skip every path under validation/jin/ or .jin/ at the repository top.
    Send the remaining files to G1 together, in order and once each. If none remain, do not load land.
    """
    checked = list(dict.fromkeys(changed))
    if host.runs_ccjin(t):
        checked = [f for f in checked if not host.receipt_path(f)]
    if not checked:
        return []
    land = host.land_module()
    zone = record["zone"]
    return [{"kind": "outside-walls", "where": f,
             "what": f"Reason: outside-walls {f} changed but is outside zone {zone}'s walls (SPEC v5.5 §18 step 3); "
                     "fix: take it off the request (only ccjin writes under validation/jin/; a change another lane "
                     "owns goes to the orchestrator as one NOTE), then plan-check again"}
            for f in land.g1_outside_walls(land.Team(t.manifest, create=False), record, checked)]
