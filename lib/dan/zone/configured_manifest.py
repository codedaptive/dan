"""The team's TOML manifest that CODETEAM_MANIFEST names, a leading `~` read as HOME (configured_manifest)."""
import sys
from collections.abc import Mapping

from dan.model.errors import ManifestError, TextError
from dan.model.team import Team

# One stderr report per process: a zone-tool command reads the manifest several times.
_reported = False


def configured_manifest(environ: Mapping[str, str], *, ports) -> Team | None:
    """The parsed TOML manifest CODETEAM_MANIFEST names; None when the variable is unset or empty, or the file cannot
    be read or parsed as TOML. A read or parse failure also prints one stderr line naming the path and the error, at
    most once per process."""
    path = environ.get("CODETEAM_MANIFEST")
    if not path:
        return None
    try:
        return ports.files.read_manifest(ports.expand(path))
    except (OSError, TextError, ManifestError) as error:
        global _reported
        if not _reported:
            _reported = True
            print(f"zone-tool: CODETEAM_MANIFEST {path} cannot be read or parsed: {error}", file=sys.stderr)
        return None
