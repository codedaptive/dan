"""_session_sources: what a session row reads from its files, refreshed every 5 s."""
from pathlib import Path

from ._transcript_info import _transcript_info
from ._worktree_root import _worktree_root
from .count_compactions import count_compactions
from .project_dirs import project_dirs
from .read_metrics import read_metrics
from .read_subagents import read_subagents
from .seat_cost_today import seat_cost_today
from .transcript_path import transcript_path


def _find_transcript(ports, ctx, rec, metrics):
    """The session's transcript: the path found on an earlier refresh while it exists, else transcript_path with
    the status-line record's path as its hint. Its last resort, a look in every projects folder (hundreds of
    stats, the folder listed once per collect() call), runs at most every 30 s per session id: a sid that
    neither state.json nor the status line places is usually one whose transcript is gone."""
    sid = rec.get("sid")
    if not sid:
        return None
    known = ctx.cache.transcript_paths.get(sid)
    if known and ports.files.exists(known):
        return known
    hint = (metrics or {}).get("transcript_path")
    path = transcript_path(ports, rec, ctx.projects, hint, [])
    if path is None and ctx.cache.due(("transcript scan", sid), ctx.now, 30):
        if ctx.project_dirs is None:
            ctx.project_dirs = project_dirs(ports, ctx.projects)
        path = transcript_path(ports, rec, ctx.projects, hint, ctx.project_dirs)
    if path:
        ctx.cache.transcript_paths[sid] = path
    return path


def _metrics_candidates(ports, ctx, s, root, cwd=None):
    """Log basenames mapped to seat roots, launch folders before transcript cwd folders; the first name wins."""
    folders = [(str(s.cwd), root or str(s.cwd)), (root, root or str(s.cwd))]
    if cwd:
        cwd_root = _worktree_root(ports, ctx.cache, cwd) or cwd
        folders.extend(((cwd, cwd_root), (cwd_root, cwd_root)))
    candidates = {}
    for folder, seat_root in folders:
        if folder:
            candidates.setdefault(Path(folder).name, seat_root)
    return candidates


def _find_metrics(ports, ctx, s, root, sid, cwd=None):
    """(log path, newest record, seat root) from launch and transcript-cwd candidates. Duplicate basenames are read
    once; the earlier candidate wins ties. A record without a timestamp loses to any dated record."""
    if ctx.metrics is None:
        return None, None, None
    records = []
    for name, seat_root in _metrics_candidates(ports, ctx, s, root, cwd).items():
        log = ctx.metrics / f"{name}.jsonl"
        m = read_metrics(ports, log, sid, ctx.cache)
        if m:
            records.append((log, m, seat_root))
    return max(records, key=lambda row: row[1]["ts"] if row[1]["ts"] is not None else float("-inf"),
               default=(None, None, None))


def _session_sources(ports, ctx, s, rec, root):
    """What a session row takes from its files: the status-line record and seat cost, the transcript's turn state,
    tools, tool trace and per-turn tokens, its compactions and its subagents."""
    sid = rec.get("sid")
    log, m, seat_root = _find_metrics(ports, ctx, s, root, sid) if sid else (None, None, None)
    path = _find_transcript(ports, ctx, rec, m)
    info = _transcript_info(ports, path, ctx.cache) if path else None
    if sid and info and info["cwd"]:
        # With stable files, the first pass is also the answer unless cwd adds a new log basename.
        if _metrics_candidates(ports, ctx, s, root, info["cwd"]).keys() - _metrics_candidates(ports, ctx, s, root).keys():
            log, m, seat_root = _find_metrics(ports, ctx, s, root, sid, info["cwd"])
    src = {"metrics": m, "info": info,
           "agents": read_subagents(ports, Path(path).with_suffix(""), ctx.now, ctx.cache) if path else []}
    if m:
        # Compactions are rare and only counted, so the spec reads them every 30 s.
        src["compactions"] = ctx.cache.every(("compactions", path), ctx.now, 30,
                                             lambda: count_compactions(ports, path, ctx.cache)) if path else (None, False)
        src["seat_today_usd"] = seat_cost_today(ports, log, ctx.now, ctx.cache, seat_root)
        src["seat_today_partial"] = ctx.cache.follow[("metrics", str(log))]["partial"]
    return src
