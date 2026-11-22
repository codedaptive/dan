from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fix_forward_owner(team: Team, path: str) -> str:
    """The zone that fixes forward what is found at path: its specific owner (specific_owner), else the zone the
    team's test owner map gives the path's file stem (mapped_test_owner; "test_x" for tests/test_x.py), else "orc"."""
    return host.specific_owner(team, path) or host.mapped_test_owner(team, host.Path(path).stem) or "orc"
