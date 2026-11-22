"""_builds: the snapshot's builds: the queues, warms, largest build folders and build processes."""
from pathlib import Path

from .. import model
from .build_procs import build_procs, BUILD_TOOLS
from .read_queue import read_queue
from .read_warm import read_warm


def _builds(ctx, teams, ps):
    sessions = [s for t in teams for s in t["sessions"]]
    agents = [a for s in sessions for a in s["agents"] if a["worktree"]]
    watched = sorted({w for s in sessions for w in (s["worktree"], s["cwd"]) if w} | {a["worktree"] for a in agents})
    disk_worktrees = [w for t in teams for w in (t.get("disk") or {}).get("worktrees", [])]
    # Warms are looked for in every worktree a session or a running subagent works in, and in those the last disk
    # scan found; the result is reused for 10 s, since a warm lasts minutes.
    warm_set = sorted({s["worktree"] for s in sessions if s["worktree"]}
                      | {a["worktree"] for a in agents if not a["finished"]}
                      | {w["path"] for w in disk_worktrees})
    warms = ctx.cache.every("warms", ctx.now, 10, lambda: [
        w for w in (read_warm(wt, ctx.alive, ctx.now) for wt in warm_set) if w])
    build_dirs = ({"path": w["path"], "part": p, "size_gb": gb} for w in disk_worktrees
                  for p, gb in w.get("parts", {}).items() if p in model.BUILD_PARTS)
    # The queues and their runners' state every 5 s: the cadence of the ps their pids are checked against.
    queues = ctx.cache.every("queue", ctx.now, 5, lambda: _queues(ctx))
    return {"queues": queues, "warms": warms, "largest": sorted(build_dirs, key=lambda b: -b["size_gb"])[:5],
            "procs": _procs(ctx.cache, ps, watched)}


def _queues(ctx):
    """Each folder of ctx.queue_dirs() that read_queue gives a row for (it holds a job or has a live runner), in
    order, as {"label", **read_queue}. ctx.queue_conf (the caller's or $CODETEAM_QUEUE_CONF) configures the first
    folder only; every other folder, and the first when no config is given, reads queue.toml in its own parent,
    since each runner reads its own."""
    queues = []
    for i, (label, folder) in enumerate(ctx.queue_dirs()):
        conf = Path(ctx.queue_conf) if i == 0 and ctx.queue_conf else folder.parent / "queue.toml"
        queue = read_queue(folder, conf, ctx.alive, ctx.now)
        if queue is not None:
            queues.append({"label": label, **queue})
    return queues


def _procs(cache, ps, watched):
    """worktree -> pids of its build processes; None when ps did not answer, so no agent is called stalled.
    Worked out again only when ps ran again (it is the same dict between its runs) or the watched set changed.
    ps lists about 1 MB of args (some shell commands are tens of KB) and a process usually lives across many ps
    runs, so each (pid, args) is tested for BUILD_TOOLS once, and a build-tool line is given to build_procs once
    per worktree."""
    if ps is None:
        return None
    if cache.procs is None or cache.procs[0] is not ps or cache.procs[1] != watched:
        cache.proc_matches = {(pid, p["args"]): _line_matches(cache.proc_matches, pid, p, watched)
                              for pid, p in ps.items()}
        tools = [(pid, m) for (pid, _), m in cache.proc_matches.items() if m is not None]
        cache.procs = (ps, watched, {wt: [pid for pid, m in tools if m[wt]] for wt in watched})
    return cache.procs[2]


def _line_matches(seen, pid, p, watched):
    """One ps line's Cache.proc_matches entry: None when its args name no build tool, else whether build_procs
    matches it, per watched worktree. seen holds the last ps run's entries; only what they lack is worked out."""
    key = (pid, p["args"])
    known = seen[key] if key in seen else ({} if any(t in p["args"] for t in BUILD_TOOLS) else None)
    for wt in () if known is None else watched:
        if wt not in known:
            known[wt] = bool(build_procs({pid: p}, wt))
    return known
