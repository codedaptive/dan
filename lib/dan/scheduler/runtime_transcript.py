"""Runtime.transcript: the path of a session's Claude Code transcript."""
import os

from .follow_clear import follow_clear
from .turn_source import TurnSource


def transcript(self, rec):
    """The session's Claude Code transcript (~/.claude/projects/<dir>/<sid>.jsonl; a resume appends to it). After the
    loop's /clear (rec["cleared_at"]) Claude Code may go on in a new file: follow_clear looks for it first."""
    if rec.get("harness") == "codex":
        return TurnSource.for_seat(self.files, rec, self.log)
    if rec.get("cleared_at"):
        followed = follow_clear(self.files, rec, self.clock.now())
        if followed:
            return followed
    sid = rec.get("sid")
    if not sid:
        return None
    p = rec.get("transcript")
    if p and os.path.basename(p) == f"{sid}.jsonl" and self.files.exists(p):
        return p
    hits = sorted(self.files.glob(self.files.expanduser(f"~/.claude/projects/*/{sid}.jsonl")), key=lambda path: self.files.info(path).mtime)
    if hits:
        rec["transcript"] = hits[-1]
        return hits[-1]
    return None
