import os

from zone_guard.config import TEAM_ROOT


def reaches_allow_file(p):
    """Whether a write or run at the resolved path p reaches the team's allow list (team/guard-allow.toml): p is the
    file itself, by identity (a hard link to it, or a case variant on a case-insensitive disk) or by case-folded path,
    or p is a folder above it, which a copy into or a remove of the folder would reach. A lane that could write the
    list could widen its own grants (Orc #14673). False with no team root (no list)."""
    if TEAM_ROOT is None:
        return False
    control = os.path.realpath(TEAM_ROOT / "team" / "guard-allow.toml")
    p = os.fspath(p)
    if os.path.exists(p) and os.path.exists(control) and os.path.samefile(p, control):
        return True
    folded = control.casefold()
    return p.casefold() == folded or folded.startswith(os.path.join(p, "").casefold())
