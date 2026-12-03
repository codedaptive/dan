"""The ledger rows of a lane whose lead the patrol judges (SPEC-api-retry-wait-2026-12-02 §4.6), with v1.lane_work's
own skip rules (bin/land_v55/session/runtime/lane_work.py)."""
import re


def judged_rows(t, n, rows, active, dead) -> dict:
    """The judged rows of lane n, in ledger order and once, each mapped to its trees: every dead row (with or without a
    ledger row), each active row with a tree, and each other non-queued row with a tree that v1.lane_work's skip rules
    do not skip (a stage token naming an awaited feature; on a landing team a WAIT_STAGE stage or a tree the landing
    tool holds). rows, active and dead are v1.lane_work's. The skip rules are read only when a row in neither v1 list
    has a tree."""
    from .team import v1
    listed = set(active) | set(dead)
    trees, rules = {}, None
    for m in dict.fromkeys([name for name, stage, _ in rows if stage != "queued" or name in listed] + list(dead)):
        ts = _row_trees(t, n, rows, m)
        if m not in dead and not ts:
            continue
        if m not in listed:
            unskipped, landing = rules = rules or _unskipped(t, n, rows)
            if m not in unskipped or landing and any(v1._landing_holds(t, p) for p in ts):
                continue
        trees[m] = ts
    return trees


def _unskipped(t, n, rows) -> tuple[set, bool]:
    """The names of lane n's non-queued ledger rows whose stage v1.lane_work does not skip (no [A-Za-z0-9._-]+ token
    of it is an awaited feature, v1.awaited; on a landing team it does not match v1.WAIT_STAGE), and whether the team
    is a landing team (v1.landing)."""
    from .team import v1
    waits, landing = v1.awaited(t, n), v1.landing(t)
    return {name for name, stage, _ in rows if stage != "queued"
            and not waits.intersection(re.findall(r"[A-Za-z0-9._-]+", stage))
            and not (landing and v1.WAIT_STAGE.match(stage))}, landing


def _row_trees(t, n, rows, name) -> list:
    """The trees of the lead ids of lane n's ledger rows named `name` (v1._lead_paths)."""
    from .team import v1
    return [p for row, _, wts in rows if row == name
            for p in v1._lead_paths(t, n, [w for w in wts.split(",") if w and w != "-"])]
