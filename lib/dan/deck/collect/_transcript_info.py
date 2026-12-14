"""_transcript_info: a transcript's state, tools, trace and turns from its cached tail window."""

from ._tail_window import _tail_window
from .recent_tools import recent_tools
from .recent_trace import recent_trace
from .turn_stats import turn_stats


def _transcript_info(ports, path, cache):
    """The turn state, last tool calls, tool trace, per-turn tokens (turn_stats) and last non-empty cwd from a
    transcript's incremental tail window."""
    try:
        st = ports.files.info(path)
    except OSError:
        return None
    sig = (st.inode, st.mtime_ns, st.size)
    hit = cache.transcripts.get(path)
    if not hit or hit[0] != sig:
        window = _tail_window(ports, path, st, hit[2] if hit else None)
        records = window["records"]
        info = {"state": window["state"], "mtime": st.mtime,
                "tools": recent_tools(records), "trace": recent_trace(records), "turns": turn_stats(records),
                "cwd": next((r["cwd"] for r in reversed(records)
                             if isinstance(r.get("cwd"), str) and r["cwd"]), None)}
        hit = cache.transcripts[path] = (sig, info, window)
    return hit[1]
