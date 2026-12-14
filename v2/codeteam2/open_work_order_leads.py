"""A lane's open work orders whose lead is at work, counted by the patrol as running leads: judged by the lead's
own records (lead_state, SPEC-api-retry-wait-2026-12-02 §4.4), by its tree only when no lead is found."""
from pathlib import Path

from .lead_state import at_work, lead_state


def open_work_order_leads(t, lane, records, skip, now, rec) -> list[str]:
    """The "wo" names of lane's open work-order records (work_order_records) whose lead is at work. A tree whose lead
    lead_state finds (rec: the lane's session record) counts only when that lead is blocked, in the retry wait or
    quiet; a dead or handed-back lead never counts, whoever is inside its tree or however recent its activity. When
    no lead is found the tree is measured: someone inside (v1._someone_inside), or activity within
    v1.PATROL_DEAD_MIN. Left out: other lanes' records (before any tree is judged), queued or held ones, a missing
    tree, a tree in skip (resolved paths a ledger row already judges or waits on), and one the landing tool holds
    (v1._landing_holds). The landing tool's own docs- and revert-orders count like any other. A tree named by two
    records counts once. t: v1's team."""
    from codeteam2.program import v1
    out, seen = [], set(skip)
    for wo in records:
        if wo["zone"] != lane or wo.get("queued") or wo.get("held"):
            continue
        tree = Path(wo["tree"])
        if not tree.is_dir() or tree.resolve() in seen or v1._landing_holds(t, tree):
            continue
        if at_work(lead_state(rec, [tree]), lambda: (
                v1._someone_inside(tree) or now - v1._last_activity(tree) < v1.PATROL_DEAD_MIN * 60)):
            seen.add(tree.resolve())
            out.append(wo["wo"])
    return out
