"""Runtime.transcript: the path of a session's Claude Code transcript."""
import os


def transcript(self, rec):
    """The session's Claude Code transcript (~/.claude/projects/<dir>/<sid>.jsonl; a resume appends to it)."""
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
