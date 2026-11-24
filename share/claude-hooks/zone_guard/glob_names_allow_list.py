import fnmatch
import os

from zone_guard.config import TEAM_ROOT

_GLOB = "*?["   # the characters that make a shell word a pattern the shell expands before the command runs


def _parts(p):
    return [c for c in p.split(os.sep) if c]


def glob_names_allow_list(pattern, cwd):
    """Whether the path `pattern`, read against cwd, is a shell pattern (a component holding *, ? or [) that could
    name the team's allow list (team/guard-allow.toml, resolved) or a folder above it. The part before the first
    pattern component is resolved as the guard resolves paths; the rest is matched against the list's path component
    by component (fnmatch, case-folded), the pattern having no more components than the path: a shorter one names a
    folder above the list. False with no pattern, no team root,
    or a relative pattern with cwd unknown."""
    if TEAM_ROOT is None or (cwd is None and not os.path.isabs(os.path.expanduser(pattern))):
        return False
    parts = os.path.normpath(os.path.join(cwd or "", os.path.expanduser(pattern))).split(os.sep)
    k = next((i for i, c in enumerate(parts) if any(g in c for g in _GLOB)), None)
    if k is None:
        return False
    full = _parts(os.path.realpath(os.sep.join(parts[:k]) or os.sep)) + parts[k:]
    control = _parts(os.path.realpath(TEAM_ROOT / "team" / "guard-allow.toml"))
    return len(full) <= len(control) and all(
        fnmatch.fnmatchcase(c.casefold(), p.casefold()) for c, p in zip(control, full)
    )
