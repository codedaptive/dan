# slow_tests_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def slow_tests_path(team) -> Path:
    """The slow-tests follow-ups, a list of entries (R-26)."""
    return team.dir / "slow-tests.json"
