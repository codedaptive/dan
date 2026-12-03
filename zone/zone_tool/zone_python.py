"""The interpreter a ccjin command runs with (zone_python)."""
from collections.abc import Mapping

# The team's port (product layer, "Ports") when ZONE_PYTHON is unset.
_PYTHON = "/opt/homebrew/bin/python3"


def zone_python(environ: Mapping[str, str]) -> str:
    """ZONE_PYTHON when set and non-empty, else the team's python3."""
    return environ.get("ZONE_PYTHON") or _PYTHON
