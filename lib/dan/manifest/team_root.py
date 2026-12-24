from pathlib import PurePath

from dan.manifest.reader import landing_root


def team_root_real(team, stem: str, expand, realpath) -> str | None:
    try:
        root = realpath(expand(landing_root(team, stem)))
    except (OSError, ValueError, TypeError, RuntimeError):
        return None
    return root if PurePath(root).is_absolute() else None
