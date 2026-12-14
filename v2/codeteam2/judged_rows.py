"""The ledger rows of a lane whose lead the patrol judges (SPEC-api-retry-wait-2026-12-02 §4.6), with v1.lane_states'
own skip rules (bin/land_v55/session/runtime/_row_waits.py) and a wait row (wait_rows) skipped on every team."""
import re


def judged_rows(t, n, rows, active, dead, waiting) -> dict:
    """The judged rows of lane n, in ledger order and once, each mapped to (trees, ids): ids are its ledger rows' tree
    tokens and trees their paths (v1._lead_paths). Judged: every dead row that is not a wait row (with or without a
    ledger row), each active row with a tree or an `agent-` token, and each other non-queued row with one that v1's skip
    rules do not skip (a stage token naming an awaited feature; on a landing team a tree the landing tool holds). A row
    named in waiting (the lane's wait_rows) is never judged, on any team and in any list. rows, active and dead are
    v1.lane_states'. The skip rules are read only when a row in neither v1 list has a tree or an `agent-` token."""
    from codeteam2.program import v1
    listed = set(active) | set(dead)
    judged, rules = {}, None
    for m in dict.fromkeys([name for name, stage, _ in rows if stage != "queued" or name in listed] + list(dead)):
        ids = [w for row, _, wts in rows if row == m for w in wts.split(",") if w and w != "-"]
        ts = v1._lead_paths(t, n, ids) if ids else []
        if m in waiting or m not in dead and not ts and not any(w.strip().startswith("agent-") for w in ids):
            continue
        if m not in listed:
            unskipped, landing = rules = rules or _unskipped(t, n, rows)
            if m not in unskipped or landing and any(v1._landing_holds(t, p) for p in ts):
                continue
        judged[m] = (ts, ids)
    return judged


def _unskipped(t, n, rows) -> tuple[set, bool]:
    """The names of lane n's non-queued ledger rows whose stage names no awaited feature (no [A-Za-z0-9._-]+ token of
    it is in v1.awaited), and whether the team is a landing team (v1.landing)."""
    from codeteam2.program import v1
    waits = v1.awaited(t, n)
    return {name for name, stage, _ in rows if stage != "queued"
            and not waits.intersection(re.findall(r"[A-Za-z0-9._-]+", stage))}, v1.landing(t)
