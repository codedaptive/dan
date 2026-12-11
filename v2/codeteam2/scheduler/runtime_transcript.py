"""Runtime.transcript: the path of a session's Claude Code transcript."""
import os

# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (v2/tests/integration/test_loop.py, v2/tests/test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from .follow_clear import follow_clear


def transcript(self, rec):
    """The session's Claude Code transcript (~/.claude/projects/<dir>/<sid>.jsonl; a resume appends to it). After the
    loop's /clear (rec["cleared_at"]) Claude Code may go on in a new file: follow_clear looks for it first."""
    if rec.get("cleared_at"):
        followed = follow_clear(rec, _pkg.ts())
        if followed:
            return followed
    sid = rec.get("sid")
    if not sid:
        return None
    p = rec.get("transcript")
    if p and os.path.basename(p) == f"{sid}.jsonl" and os.path.exists(p):
        return p
    import glob
    hits = sorted(glob.glob(os.path.expanduser(f"~/.claude/projects/*/{sid}.jsonl")), key=os.path.getmtime)
    if hits:
        rec["transcript"] = hits[-1]
        return hits[-1]
    return None
