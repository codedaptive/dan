"""A subagent's flags: stalled, waiting on a finished child, orphan."""
from ._finished_after import _finished_after
from ._status import _status


def agent_flags(agent: dict, agents: list[dict], sess: dict, ps_by_worktree: dict | None, now: float,
                th: dict, *, zit_waits: dict[str, str] | None = None) -> dict:
    """stalled: silent for stall_s with no build process in its worktree (the agent's, else its session's), and never
    when ps_by_worktree is None: with no process list the deck cannot tell, so it assumes the agent is alive.
    waiting on a finished child: its turn ended and a child finished after its last write. orphan: still writing while its
    session has exited."""
    live = not agent["finished"]
    silent = now - agent["last_write"] >= th["stall_s"]
    worktree = agent.get("worktree") or sess.get("worktree") or sess.get("cwd")
    children = [a for a in agents if a.get("parent") == agent["id"]]
    stalled, waiting = _work_flags(worktree, live and silent, ps_by_worktree, zit_waits)
    return {"stalled": stalled, "waiting_on_lock": waiting,
            "waiting_on_finished_child": live and agent.get("last_state") == "ended"
            and _finished_after(children, agent["last_write"], th),
            "orphan": live and not silent and _status(sess) == "absent"}


def _work_flags(worktree, quiet, procs, zit_waits):
    if not quiet:
        return False, None
    waiting = (zit_waits or {}).get(worktree)
    return waiting is None and procs is not None and not procs.get(worktree), waiting
