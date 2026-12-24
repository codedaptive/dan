"""mode_subagent_stop: the SubagentStop hook, which starts Wuji's snapshot of the subagent's own folder.

Stdlib only.
"""
import json

from dan.hooks.subagent_tail_bytes import SUBAGENT_TAIL_BYTES
from dan.hooks.zone_guard.ccwuji_snapshot import ccwuji_snapshot


def mode_subagent_stop(ctx, d):
    try:
        path = d.get("agent_transcript_path")
        if not path:
            return
        for line in reversed(ctx.read_tail(path, SUBAGENT_TAIL_BYTES) or []):
            try:
                record = json.loads(line)
                cwd = record.get("cwd") or (record.get("payload") or {}).get("cwd")
            except (ValueError, AttributeError):
                continue
            if isinstance(cwd, str) and cwd:
                ccwuji_snapshot(ctx, cwd)
                return
    except Exception:
        return
