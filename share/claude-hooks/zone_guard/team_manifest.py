"""team_manifest: the team's manifest TOML, parsed once per process and shared by every check that reads it."""
import tomllib

from zone_guard import state
from zone_guard.manifest import manifest


def team_manifest() -> dict:
    """The parsed manifest (zone_guard.manifest names it), read on first use; {} when it cannot be read or parsed,
    which every reader takes as a jj team with no [land] settings."""
    if state._MANIFEST is None:
        try:
            with open(manifest(), "rb") as f:
                state._MANIFEST = tomllib.load(f)
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
            state._MANIFEST = {}
    return state._MANIFEST
