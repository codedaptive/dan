from zone_guard.config import ORC, TEAM_ROOT
from zone_guard.in_repository import in_repository
from zone_guard.reaches_allow_file import reaches_allow_file


def ask_orc(ask):
    """The sentence a refusal ends with when its path is outside every worktree of this repository (in_repository):
    how to ask the orchestrator to list it in team/guard-allow.toml (guard_allow). ask is None or (path, kind); ""
    when there is no refused path, no team root (a session with no lane worktree has no list), or the path is in a
    worktree of the repository, another lane's included, where the list never lifts a refusal, or the path reaches the
    list file (reaches_allow_file: the file or a folder above it), which no entry grants (Orc #14673). Only refusals the list can lift carry
    an ask (writes and runs, never git or jj), so only they get it (Orc #14213)."""
    if ask is None or TEAM_ROOT is None or in_repository(ask[0]) or reaches_allow_file(ask[0]):
        return ""
    path, kind = ask
    return (f"If this lane needs it, ask {ORC} to add {path} ({kind}) to team/guard-allow.toml; "
            "it takes effect on your next call.")
