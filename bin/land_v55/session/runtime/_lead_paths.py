from __future__ import annotations

from dan.paths.lead_trees import lead_trees

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _lead_paths(t, n, ids):
    """Worktree paths for the lead ids on a ledger row: a path as written; else lane requests/, then (branch flow v5)
    the lane's work order trees under <root>/wo/<lane>/ by the id as written or as agent-<id>, then the store. A row
    staged with a work order's name or agent id, not its tree's full path, counts its lead (Orc-Aimodel #4472:
    patrol called aimodel research SERIAL, '0 lead running', while two leads were live in their work order trees; the
    rows still read 'queued · -', and a row staged with only the agent id would have found no tree either)."""
    out = []
    wo_root = host.Path(t.root) / "wo" / n if getattr(t, "root", None) else None
    for raw in ids:
        for cand in lead_trees(raw, t.lane_dir(n), wo_root, t.repo):
            if cand.is_dir():
                out.append(cand); break
    return out
