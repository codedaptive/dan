"""Whether the session's team is a ccjin team (jin_team)."""
from collections.abc import Mapping

from dan.manifest.reader import uses_jin
from dan.zone.configured_manifest import configured_manifest


def jin_team(environ: Mapping[str, str], *, ports) -> bool:
    return uses_jin(configured_manifest(environ, ports=ports) or {})
