from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def path_test_owner(team: Team, path: str) -> str | None:
    """The zone the team's test owner map gives the test at path (mapped_test_owner), "orc" on a tie, or None.

    The map is asked with the path's file stem ("test_x" for tests/test_x.py), or with the path as given when the stem
    has a "." (lab/check.test.ts), so mapped_test_owner's dotted-name rule cannot match the stem's last part."""
    stem = host.Path(path).stem
    return host.mapped_test_owner(team, path if "." in stem else stem)
