"""Whether the missing-agent check's resume was cancelled to keep a session's background work."""
from collections.abc import Mapping


def resume_cancelled(rec: Mapping, now: float) -> bool:
    """True when the resume was asked for this very start (no new start since) and confirm_exit cancelled its
    exit: no exit pending, and the session is left alone for its background work until bg_until."""
    resumed = rec.get("agents_resumed")
    return bool(resumed and resumed == rec.get("starting_at") and not rec.get("stopping_at")
                and (rec.get("bg_until") or 0) > now)
