from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _request_branch(w):
    """The branch of a request worktree recorded on a ledger row: a ccwuji request folder .../wo/<zone>/<name> ->
    req/<zone>/rwt-<name>; an id, agent-<id>, or any other path -> worktree-agent-<id>."""
    p = host.Path(w)
    if "/" in w and p.parent.parent.name == "wo":
        return f"req/{p.parent.name}/rwt-{p.name}"
    i = p.name if "/" in w else w
    return "worktree-" + (i if i.startswith("agent-") else f"agent-{i}")
