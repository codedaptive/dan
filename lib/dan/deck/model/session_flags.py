"""A session's own flags: between turns, blocked, held mail, a permission prompt, typing, API error,
waiting on a finished child."""
from ._finished_after import _finished_after
from ._status import _status


def session_flags(sess, now, th):
    """The session's own flags. waiting_on_finished_child looks at its depth-1 subagents (those with no parent
    agent), against the transcript's last write; an exited session waits for nothing. A permission prompt is up
    when prompt_first_seen or prompt_since is set, and has waited since prompt_first_seen when that is set (the
    prompt's first sighting), else since prompt_since."""
    since = (sess.get("herdr") or {}).get("since")
    blocked = _status(sess) == "blocked"
    mtime = sess.get("transcript_mtime")
    first_seen = sess.get("prompt_first_seen")
    prompt_start = first_seen if first_seen is not None else sess.get("prompt_since")
    children = [a for a in sess.get("agents") or [] if a.get("parent") is None]
    return {"between_turns": _status(sess) == "working" and sess.get("transcript_state") == "ended",
            "blocked": blocked, "blocked_for_s": now - since if blocked and since is not None else None,
            "held": ((sess.get("mail") or {}).get("held") or 0) > 0,
            "permission_prompt": prompt_start is not None,
            "permission_prompt_for_s": now - prompt_start if prompt_start is not None else None,
            "typing": bool(sess.get("draft_since")), "api_error": bool(sess.get("api_error")),
            "waiting_on_finished_child": _status(sess) != "absent" and sess.get("transcript_state") == "ended"
            and mtime is not None and _finished_after(children, mtime, th)}
