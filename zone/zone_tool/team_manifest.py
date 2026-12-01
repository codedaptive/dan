"""The team's TOML manifest that CODETEAM_MANIFEST names, a leading `~` read as HOME (team_manifest)."""
from collections.abc import Mapping
import os
from pathlib import Path
import tomllib


def team_manifest(environ: Mapping[str, str]) -> dict | None:
    """The parsed TOML manifest CODETEAM_MANIFEST names; None when the variable is unset or empty, or the file cannot
    be read or parsed as TOML."""
    path = environ.get("CODETEAM_MANIFEST")
    if not path:
        return None
    try:
        return tomllib.loads(Path(os.path.expanduser(path)).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
