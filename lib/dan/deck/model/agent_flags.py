"""A subagent's flags: stalled, superseded by, waiting on a lock and its holder, waiting on a finished child, orphan."""
from ._finished_after import _finished_after
from ._status import _status


def agent_flags(agent: dict, agents: list[dict], sess: dict, ps_by_worktree: dict | None, now: float,
                th: dict, *, zit_waits: dict[str, dict] | None = None) -> dict:
    """stalled: live and silent for stall_s with no build process in its worktree (the agent's, else its session's)
    and no join waiting on a zit lock there, and never when ps_by_worktree is None (with no process list the deck
    cannot tell, so it assumes the agent is alive) or when it is superseded. superseded_by: for a live agent with a
    description, the first 7 characters of the id of an agent described '<description> (resume)' that started after
    its last write; else None. waiting_on_lock and lock_holder: only when live, silent and not superseded;
    otherwise both None. waiting_on_lock: the zone whose zit lock a join in the agent's worktree waits on
    (zit_waits[worktree]["zone"]); else None. lock_holder: that lock's live holder {pid, command} from the
    lock file's record (zit_waits[worktree]["holder"]), else None. waiting on a finished
    child: its turn ended and a child finished more than child_grace_s after the agent's last write. orphan: still
    writing while its session has exited."""
    superseded_by = _superseded_by(agent, agents)
    live = not agent["finished"]
    silent = now - agent["last_write"] >= th["stall_s"]
    worktree = agent.get("worktree") or sess.get("worktree") or sess.get("cwd")
    children = [a for a in agents if a.get("parent") == agent["id"]]
    stalled, waiting = _work_flags(worktree, live and silent and superseded_by is None, ps_by_worktree, zit_waits)
    return {"stalled": stalled, "superseded_by": superseded_by,
            "waiting_on_lock": waiting["zone"] if waiting else None,
            "lock_holder": waiting["holder"] if waiting else None,
            "waiting_on_finished_child": live and agent.get("last_state") == "ended"
            and _finished_after(children, agent["last_write"], th),
            "orphan": live and not silent and _status(sess) == "absent"}


def _superseded_by(agent, agents):
    if agent["finished"] or not agent.get("description"):
        return None
    resume = agent["description"] + " (resume)"
    for other in agents:
        if other.get("description") == resume and (started := other.get("started")) is not None:
            if started > agent["last_write"]:
                return other["id"][:7]
    return None


def _work_flags(worktree, quiet, procs, zit_waits):
    if not quiet:
        return False, None
    waiting = (zit_waits or {}).get(worktree)
    return waiting is None and procs is not None and not procs.get(worktree), waiting
