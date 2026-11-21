from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _request_branch(w):
    """The branch of a request worktree recorded on a ledger row (an id, agent-<id>, or a path)."""
    i = host.Path(w).name if "/" in w else w
    return "worktree-" + (i if i.startswith("agent-") else f"agent-{i}")
