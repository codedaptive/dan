from zone_guard.classify import classify
from zone_guard.config import SWT
from zone_guard.protected import protected
from zone_guard.worktree_root import worktree_root


def inside_walls(p):
    """Whether the package-manager check counts the resolved path p as inside the session's walls. A session with no
    lane worktree (the orchestrator, a designer, Kong) has no zone, so for it inside is a git worktree under ~/devlop
    or ~/dev_docs; a lane's inside is its zone."""
    if not SWT:
        return protected(p) and worktree_root(p) is not None
    return classify(p) == "zone"
