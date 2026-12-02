"""The team's TOML manifest that CODETEAM_MANIFEST names, a leading `~` read as HOME (team_manifest)."""
from collections.abc import Mapping
import os
import sys
from pathlib import Path
import tomllib

# One stderr report per process: a zone-tool command reads the manifest several times.
_reported = False


def team_manifest(environ: Mapping[str, str]) -> dict | None:
    """The parsed TOML manifest CODETEAM_MANIFEST names; None when the variable is unset or empty, or the file cannot
    be read or parsed as TOML. A read or parse failure also prints one stderr line naming the path and the error, at
    most once per process."""
    path = environ.get("CODETEAM_MANIFEST")
    if not path:
        return None
    try:
        return tomllib.loads(Path(os.path.expanduser(path)).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        global _reported
        if not _reported:
            _reported = True
            print(f"zone-tool: CODETEAM_MANIFEST {path} cannot be read or parsed: {error}", file=sys.stderr)
        return None
