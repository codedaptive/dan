"""Following a session's transcript across /clear."""
import glob
import json
import os
from collections.abc import Mapping

TAIL = 400_000      # the transcript tail scheduler's own scans read


def _names(path: str, marked: Mapping[str, object]) -> bool:
    """True when a [codeteam] prompt in the transcript's tail names the marked message's header."""
    from .scheduler import _record_prompt, _tail_lines, prompt_names    # read at call time: scheduler imports this
    for line in _tail_lines(path, TAIL) or []:
        try:
            found = _record_prompt(json.loads(line))
        except (ValueError, AttributeError):
            continue
        if found and prompt_names(found[1], marked):
            return True
    return False


def follow_clear(rec: dict, marked: Mapping[str, object] | None) -> str | None:
    """The session's transcript after its /clear, or None while it is not found yet. After /clear Claude Code goes on
    in a new transcript file (a new session id), or may keep the old one: either way it is the .jsonl in the known
    transcript's project directory, modified at or after rec["cleared_at"], whose [codeteam] prompt names the
    fresh message's header (marked: the row of rec["cleared_for"]; None when there is none). Found: rec takes its
    sid (the file stem) and path, and the follow ends (cleared_at None)."""
    known = rec.get("transcript")
    if not known or marked is None:
        return None
    found = []
    for p in glob.glob(os.path.join(os.path.dirname(known), "*.jsonl")):
        try:
            mtime = os.path.getmtime(p)
        except OSError:
            continue        # gone since the listing
        if mtime >= rec["cleared_at"]:
            found.append((mtime, p))
    for _, p in sorted(found, reverse=True):
        if _names(p, marked):
            rec.update({"sid": os.path.basename(p)[:-len(".jsonl")], "transcript": p, "cleared_at": None})
            return p
    return None
