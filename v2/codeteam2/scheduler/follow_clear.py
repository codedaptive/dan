"""Following a session's transcript across the loop's /clear."""
import glob
import json
import os

# _tail_lines is read on the package at call time: test_deck_cache.py's patch of
# codeteam2.scheduler._tail_lines must catch any reread.
from .. import scheduler as _pkg
from ..helpers.earlier_sids import earlier_sids
from .constants import START_GRACE_S
from .last_epoch import _epoch

TAIL = 400_000          # the transcript tail the scheduler's own scans read
CLEAR_SLACK_S = 2       # a /clear record stamped this much before cleared_at still counts: cleared_at is taken
                        # after the command is typed, and the two clocks are read apart
# How Claude Code records a typed /clear (2.1.307, as the tt4-fresh-clear-deliver lead found it; not yet seen on a
# loop-typed /clear on this machine).
CLEAR_COMMAND = "<command-name>/clear</command-name>"


def _text(r):
    c = (r.get("message") or {}).get("content")
    return c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict)) \
        if isinstance(c, list) else ""


def _shows_clear(path, since):
    """True when a user record in the transcript's tail is the /clear command, stamped at or after since."""
    for line in _pkg._tail_lines(path, TAIL) or []:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("type") == "user" and _text(r).lstrip().startswith(CLEAR_COMMAND) \
                and (_epoch(r) or 0) >= since:
            return True
    return False


def follow_clear(rec, now) -> str | None:
    """The session's transcript after the loop's /clear, or None while it is not found. After /clear Claude Code goes
    on in a new transcript file (a new session id), or may keep the old one: either way it is the .jsonl in the known
    transcript's folder, modified at or after rec["cleared_at"], newest first, that shows the /clear stamped at or
    after cleared_at less CLEAR_SLACK_S. Found: rec takes its sid (the file stem) and path, a replaced sid goes to
    rec["earlier_sids"] ended at now, and the follow ends (cleared_at None). None found START_GRACE_S after the
    clear: the follow ends with nothing found, so the caller goes back to the sid it has."""
    known = rec.get("transcript")
    found = []
    for p in glob.glob(os.path.join(os.path.dirname(known), "*.jsonl")) if known else []:
        try:
            mtime = os.path.getmtime(p)
        except OSError:
            continue        # gone since the listing
        if mtime >= rec["cleared_at"]:
            found.append((mtime, p))
    for _, p in sorted(found, reverse=True):
        if _shows_clear(p, rec["cleared_at"] - CLEAR_SLACK_S):
            sid = os.path.basename(p)[:-len(".jsonl")]
            rec.update({"sid": sid, "earlier_sids": earlier_sids(rec, sid, now), "transcript": p,
                        "cleared_at": None})
            return p
    if now - rec["cleared_at"] >= START_GRACE_S:
        rec["cleared_at"] = None
    return None
