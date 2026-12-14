"""_builds: the snapshot's builds: the queues, warms and build processes."""
from pathlib import Path

from .build_procs import build_procs
from .join import JOIN
from .land import LAND
from .read_lock_holder import read_lock_holder
from .read_queue import read_queue
from .read_warm import read_warm
from .tool import TOOL


def _builds(ports, ctx, teams, ps):
    sessions = [s for t in teams for s in t["sessions"]]
    agents = [a for s in sessions for a in s["agents"] if a["worktree"]]
    watched = sorted({w for s in sessions for w in (s["worktree"], s["cwd"]) if w} | {a["worktree"] for a in agents})
    warm_set = sorted({s["worktree"] for s in sessions if s["worktree"]}
                      | {a["worktree"] for a in agents if not a["finished"]})
    warms = ctx.cache.every("warms", ctx.now, 10, lambda: [
        w for w in (read_warm(ports, wt, ctx.alive, ctx.now) for wt in warm_set) if w])
    queues = ctx.cache.every("queue", ctx.now, 5, lambda: _queues(ports, ctx))
    return {"queues": queues, "warms": warms, **_procs(ports, ctx.cache, ps, watched)}


def _queues(ports, ctx):
    """Each folder of ctx.queue_dirs() that read_queue gives a row for (it holds a job or has a live runner), in
    order, as {"label", **read_queue}. ctx.queue_conf (the caller's or $CODETEAM_QUEUE_CONF, ~ expanded)
    configures the first folder only; every other folder, and the first when no config is given, reads queue.toml
    in its own parent, since each runner reads its own."""
    queues = []
    for i, (label, folder) in enumerate(ctx.queue_dirs()):
        conf = ports.expand(Path(ctx.queue_conf)) if i == 0 and ctx.queue_conf else folder.parent / "queue.toml"
        queue = read_queue(ports, folder, conf, ctx.alive, ctx.now)
        if queue is not None:
            queues.append({"label": label, **queue})
    return queues


def _procs(ports, cache, ps, watched):
    """Match worktrees and read joins' zit lock files once per ps snapshot and watched set."""
    if ps is None:
        return {"procs": None, "zit_waits": None}
    if cache.procs is not None and cache.procs[0] is ps and cache.procs[1] == watched:
        return cache.procs[2]
    matches = {}
    procs = {wt: [] for wt in watched}
    waits = {}
    for pid, p in ps.items():
        args = p["args"]
        if not TOOL.search(args):
            continue
        key = (pid, args, p.get("cwd"))
        known = matches[key] = cache.proc_matches.get(key, {})
        wait = _join_wait(ports, pid, p, ps.keys())
        for wt in _line_matches(known, pid, p, watched):
            procs[wt].append(pid)
            if wait is not None:
                waits[wt] = wait
    cache.proc_matches = matches
    cache.procs = (ps, watched, {"procs": procs, "zit_waits": waits})
    return cache.procs[2]


def _join_wait(ports, pid, p, alive):
    if not p.get("zit") or not LAND.search(p["args"]) or not JOIN.search(p["args"]):
        return None
    try:
        holder = read_lock_holder(ports.files.read_text(Path(p["zit_lock"])), alive)
    except (OSError, UnicodeDecodeError):
        holder = None
    if holder is not None and holder["pid"] == pid:
        return None
    return {"zone": p["zit"], "holder": holder}


def _line_matches(known, pid, p, watched):
    """Yield the watched worktrees matching one tool process, computing only missing matches."""
    for wt in watched:
        if wt not in known:
            known[wt] = bool(build_procs({pid: p}, wt))
        if known[wt]:
            yield wt
