from zone_guard.config import ORC, TEAM_ROOT
from zone_guard.lane_copy import lane_copy


def ask_orc(ask):
    """The sentence a refusal ends with when its path is outside this lane's copies of the repository: how to ask
    the orchestrator to list it in team/guard-allow.toml (guard_allow). ask is None or (path, kind); "" when there is
    no refused path, no team root (a session with no lane worktree has no list), or the path is in a lane copy. Only
    refusals the list can lift carry an ask (writes and runs, never git or jj), so only they get it (Orc #14213)."""
    if ask is None or TEAM_ROOT is None or lane_copy(ask[0]):
        return ""
    path, kind = ask
    return (f"If this lane needs it, ask {ORC} to add {path} ({kind}) to team/guard-allow.toml; "
            "it takes effect on your next call.")
