import os

from zone_guard.config import TEAM_ROOT


def is_allow_file(p):
    """Whether the resolved path p is the team's allow list (team/guard-allow.toml) itself: the same file by identity
    (a hard link to it, or a case variant on a case-insensitive disk) or by case-folded path. False with no team root
    (no list)."""
    if TEAM_ROOT is None:
        return False
    control = os.path.realpath(TEAM_ROOT / "team" / "guard-allow.toml")
    p = os.fspath(p)
    if os.path.exists(p) and os.path.exists(control) and os.path.samefile(p, control):
        return True
    return p.casefold() == control.casefold()
