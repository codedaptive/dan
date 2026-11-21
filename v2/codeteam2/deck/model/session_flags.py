"""A session's own flags: between turns, blocked, held mail, typing, API error, waiting on a finished child."""
from ._finished_after import _finished_after
from ._status import _status


def session_flags(sess, now, th):
    """The session's own flags. waiting_on_finished_child looks at its depth-1 subagents (those with no parent
    agent), against the transcript's last write; an exited session waits for nothing."""
    since = (sess.get("herdr") or {}).get("since")
    blocked = _status(sess) == "blocked"
    mtime = sess.get("transcript_mtime")
    children = [a for a in sess.get("agents") or [] if a.get("parent") is None]
    return {"between_turns": _status(sess) == "working" and sess.get("transcript_state") == "ended",
            "blocked": blocked, "blocked_for_s": now - since if blocked and since is not None else None,
            "held": ((sess.get("mail") or {}).get("held") or 0) > 0,
            "typing": bool(sess.get("draft_since")), "api_error": bool(sess.get("api_error")),
            "waiting_on_finished_child": _status(sess) != "absent" and sess.get("transcript_state") == "ended"
            and mtime is not None and _finished_after(children, mtime, th)}
