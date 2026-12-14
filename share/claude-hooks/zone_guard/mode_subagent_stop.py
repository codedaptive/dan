"""mode_subagent_stop: the SubagentStop hook, which starts Wuji's snapshot of the subagent's own folder.

The hook input's cwd is the parent session's folder, so the subagent's folder is taken from its own transcript
(agent_transcript_path): the cwd of the last record carrying one. main.py runs this mode for lane sessions only.
Stdlib only.
"""
import json

from zone_guard.ccwuji_snapshot import ccwuji_snapshot
from codeteam_read_tail import read_tail

# Claude Code writes the cwd on each user and assistant record, so the last few hundred KB normally hold one; the read
# stays cheap however long the subagent ran. When the last record is longer than this window, the tail holds no whole
# record, so no snapshot is taken, silently.
_TAIL_BYTES = 300_000


def mode_subagent_stop(d):
    """Start ccwuji_snapshot of the folder the subagent last worked in, detached. No agent transcript, no record with
    a cwd, or any failure: nothing. Prints nothing, never raises, never waits."""
    try:
        path = d.get("agent_transcript_path")
        if not path:
            return
        for line in reversed(read_tail(path, _TAIL_BYTES) or []):
            try:
                cwd = json.loads(line).get("cwd")
            except (ValueError, AttributeError):
                continue
            if isinstance(cwd, str) and cwd:
                ccwuji_snapshot(cwd)
                return
    except Exception:   # any failure: a snapshot never breaks the SubagentStop hook
        return
