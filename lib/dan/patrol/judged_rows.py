from dan.manifest.landing import landing as is_landing
from dan.policy.ledger import queued_or_awaited, tree_tokens
from dan.policy.stage_lead_tokens import stage_lead_tokens
from dan.policy.stage_only_row import stage_only_row


def judged_rows(ports, t, n, rows, active, dead, waiting) -> dict:
    listed = set(active) | set(dead)
    judged, rules = {}, None
    for m in dict.fromkeys([name for name, stage, _ in rows if stage != "queued" or name in listed] + list(dead)):
        trees = [w for row, _, wts in rows if row == m for w in tree_tokens(wts)]
        ts = ports.ledger.lead_paths(t, n, trees) if trees else []
        ids = trees + [w for row, stage, _ in rows if row == m for w in stage_lead_tokens(stage)]
        if m in waiting or m not in dead and not ts and not any(w.strip().startswith("agent-") for w in ids):
            continue
        if m not in listed:
            unskipped, landing = rules = rules or _unskipped(ports, t, n, rows)
            if m not in unskipped or landing and any(ports.ledger.landing_holds(t, p) for p in ts):
                continue
        stage_only = all(stage_only_row(wts) for row, _, wts in rows if row == m)
        judged[m] = (ts, ids, stage_only or m not in listed and not ts
                     and not any(w.strip().startswith("agent-") for w in trees))
    return judged


def _unskipped(ports, t, n, rows) -> tuple[set, bool]:
    """The names of lane n's non-queued ledger rows whose stage names no awaited feature (no [A-Za-z0-9._-]+ token of
    it is in ports.ledger.awaited), and whether the team is a landing team (v1.landing)."""
    waits = ports.ledger.awaited(t, n)
    return {name for name, stage, _ in rows if not queued_or_awaited(stage, waits)}, is_landing(t)
