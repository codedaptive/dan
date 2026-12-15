"""Whether the session's team is a ccjin team (jin_team)."""
from collections.abc import Mapping

from dan.manifest.landing import jin2
from dan.manifest.reader import uses_jin
from dan.zone.configured_manifest import configured_manifest


def jin_team(environ: Mapping[str, str], *, ports) -> bool:
    return bool(jin_version(environ, ports=ports))


def jin_version(environ: Mapping[str, str], *, ports) -> int:
    """Explicit Jin 2 takes precedence over legacy receipt selection and local records."""
    team = configured_manifest(environ, ports=ports) or {}
    if isinstance(team.get("land"), dict) and jin2(team):
        return 2
    return int(uses_jin(team))
