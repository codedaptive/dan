"""Team.launch_settings, bound in the class body in team/team.py."""
import os

from .constants import CT_HOME
from .load_v1 import v1


def launch_settings(self, key, display):
    """The --settings for a session: the same as v1's write_launch_script sets (a test checks the
    keys), so a team behaves the same on either runtime."""
    t = self.t
    settings = {"autoMemoryDirectory": str(t.ledger(key) / "memory" / "auto"),
                "worktree": {"baseRef": "head"},
                "statusLine": {"type": "command",
                               "command": f"'{CT_HOME / 'bin' / 'codeteam-statusline'}' '{t.home / 'questions.md'}'"}}
    if t.compact_window_of(key):   # else Claude Code's default (Bob, 2026-10-25)
        settings["autoCompactWindow"] = t.compact_window_of(key)
    # The 1-hour prompt cache for codeteam-launched (long-running) sessions; subagents keep 5 minutes.
    settings["promptCacheTtl"] = t.m.get("session_cache_ttl", "1h")
    # What auto mode's classifier needs to know about the team's workflow (v1, 2026-10-24).
    settings["autoMode"] = {"environment": ["$defaults"] + list(v1.AUTO_MODE_ENVIRONMENT)}
    if display in os.environ.get("CODETEAM_RC_OFF", "").split(","):
        settings["remoteControlAtStartup"] = False
    return settings
