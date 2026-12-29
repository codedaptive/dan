"""mode_subagent_stop: the SubagentStop hook, which starts Wuji's snapshot of the subagent's own folder.

The hook input's cwd is the parent session's folder, so the subagent's folder is taken from its own transcript
(agent_transcript_path): the cwd of the last record carrying one. A Codex rollout carries it as payload.cwd of its
session_meta and turn_context records, and opens with the subagent's session_meta. main.py runs this mode for lane
sessions only. Stdlib only.
"""
from dan.hooks.subagent_tail_bytes import SUBAGENT_TAIL_BYTES
from dan.hooks.zone_guard.ccwuji_snapshot import ccwuji_snapshot
from dan.transcripts.tail import decoded


def mode_subagent_stop(ctx, d):
    """Start ccwuji_snapshot of the folder the subagent last worked in, detached. No agent transcript, no record with
    a cwd, or any failure: nothing. Prints nothing, never raises, never waits."""
    try:
        path = d.get("agent_transcript_path")
        if not path:
            return
        codex = d.get("harness") == "codex"
        for record in decoded(_lines(ctx, path, codex)):
            if codex:
                kind = record.get("type") if isinstance(record, dict) else None
                record = record.get("payload") if kind in ("session_meta", "turn_context") else None
            cwd = record.get("cwd") if isinstance(record, dict) else None
            if isinstance(cwd, str) and cwd:
                ccwuji_snapshot(ctx, cwd)
                return
    except Exception:
        return


def _lines(ctx, path, codex):
    """The transcript's tail, newest first; then, for a Codex rollout, its first line, which a long one's tail omits."""
    yield from reversed(ctx.read_tail(path, SUBAGENT_TAIL_BYTES) or [])
    if codex:
        yield next(ctx.ports.files.binary_lines(path), b"")
