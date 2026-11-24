import os

from zone_guard.config import TEAM_ROOT
from zone_guard.is_allow_file import is_allow_file


def reaches_allow_file(p):
    """Whether a write or run at the resolved path p reaches the team's allow list (team/guard-allow.toml): p is the
    file itself (is_allow_file), or p is a folder above it by case-folded path: a remove of the folder reaches the
    file, and a copy into it can (a file named as the list, or a directory merged onto team/). A lane that could write
    the list could widen its own grants (Orc #14673). False with no team root (no list)."""
    if is_allow_file(p):
        return True
    if TEAM_ROOT is None:
        return False
    control = os.path.realpath(TEAM_ROOT / "team" / "guard-allow.toml")
    return control.casefold().startswith(os.path.join(os.fspath(p), "").casefold())
