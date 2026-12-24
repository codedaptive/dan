from .queue_refresh import queue_refresh
from .team_refresh_commands import team_refresh_commands


def compact_instead(rt, s, st, now) -> bool:
    cmds = [c for c in team_refresh_commands(rt) if c != "/refocus"]
    return queue_refresh(rt, s, st, cmds, now, st.get(s.key, {}).get("refresh_ctx"),
                         "handoff not read back from moot, compacting instead")
