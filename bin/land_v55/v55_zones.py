from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def v55_zones(team: Team) -> list[str]:
    """The zones a v5.5 landing knows: the manifest's, then orc unless the manifest names it (SPEC v5.5 §2: orc is a
    zone whose folder is the whole repository)."""
    return [*team.zones, *([] if "orc" in team.zones else ["orc"])]
