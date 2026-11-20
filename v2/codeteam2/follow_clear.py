"""Following a session's transcript across /clear."""
from collections.abc import Callable, Mapping
import glob
import json
import os

TAIL = 400_000          # the transcript tail scheduler's own scans read
CLEAR_SLACK_S = 2       # a /clear record stamped this much before cleared_at still counts: cleared_at is taken
                        # after the command is typed, and the two clocks are read apart
CLEAR_COMMAND = "<command-name>/clear</command-name>"   # how Claude Code records a typed /clear (2.1.307)


def _text(r: dict) -> str:
    c = (r.get("message") or {}).get("content")
    return c if isinstance(c, str) else " ".join(b.get("text", "") for b in c if isinstance(b, dict)) \
        if isinstance(c, list) else ""


def _any_record(path: str, match: Callable[[dict], bool]) -> bool:
    """True when a record in the transcript's tail matches."""
    from .scheduler import _tail_lines      # read at call time: scheduler imports this module
    for line in _tail_lines(path, TAIL) or []:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and match(r):
            return True
    return False


def _matcher(rec: dict, marked: Mapping[str, object] | None) -> Callable[[dict], bool]:
    """A record that shows the file is the session's after its /clear: a [codeteam] prompt naming the fresh message's
    header, or, when the message is dropped or gone (it is never delivered, so nothing names it), the /clear command
    itself, stamped at or after cleared_at less CLEAR_SLACK_S."""
    from .scheduler import _epoch, _record_prompt, prompt_names     # read at call time: scheduler imports this
    if marked is not None and marked["state"] != "dropped":
        return lambda r: bool((found := _record_prompt(r)) and prompt_names(found[1], marked))
    since = rec["cleared_at"] - CLEAR_SLACK_S
    return lambda r: r.get("type") == "user" and _text(r).lstrip().startswith(CLEAR_COMMAND) \
        and (_epoch(r) or 0) >= since


def follow_clear(rec: dict, marked: Mapping[str, object] | None, now: float) -> str | None:
    """The session's transcript after its /clear, or None while it is not found yet. After /clear Claude Code goes on
    in a new transcript file (a new session id), or may keep the old one: either way it is the .jsonl in the known
    transcript's project directory, modified at or after rec["cleared_at"], that _matcher accepts (marked: the row
    of rec["cleared_for"], None when there is none). Found: rec takes its sid (the file stem) and path, and the
    follow ends (cleared_at None). A held message keeps the follow (it can be released). A dropped or gone one with
    no such file START_GRACE_S after the clear ends the follow with nothing found (cleared_for and cleared_at None),
    so the caller goes back to the sid it has."""
    from .scheduler import START_GRACE_S    # read at call time: scheduler imports this module
    known = rec.get("transcript")
    found = []
    for p in glob.glob(os.path.join(os.path.dirname(known), "*.jsonl")) if known else []:
        try:
            mtime = os.path.getmtime(p)
        except OSError:
            continue        # gone since the listing
        if mtime >= rec["cleared_at"]:
            found.append((mtime, p))
    match = _matcher(rec, marked)
    for _, p in sorted(found, reverse=True):
        if _any_record(p, match):
            rec.update({"sid": os.path.basename(p)[:-len(".jsonl")], "transcript": p, "cleared_at": None})
            return p
    if (marked is None or marked["state"] == "dropped") and now - rec["cleared_at"] >= START_GRACE_S:
        rec.update({"cleared_for": None, "cleared_at": None})
    return None
