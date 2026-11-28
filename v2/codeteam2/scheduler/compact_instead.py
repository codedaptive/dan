"""Clear mode's fallback once a handoff does not read back: the refresh, less the /refocus that has run."""
from .queue_refresh import queue_refresh
from .runtime_refresh_idle import REFRESH_COMMANDS


def compact_instead(rt, s, st, now) -> bool:
    """Queue the refresh (REFRESH_COMMANDS or `[v2] refresh_commands`) without /refocus for session s, logged as one
    line and sent to no one else (queue_refresh). True when it was queued."""
    cmds = [c for c in rt.team.cfg.get("refresh_commands") or REFRESH_COMMANDS if c != "/refocus"]
    return queue_refresh(rt, s, st, cmds, now, st.get(s.key, {}).get("refresh_ctx"),
                         "handoff not read back from moot, compacting instead")
