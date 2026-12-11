# load_slow_tests: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def load_slow_tests(team) -> list[dict]:
    """The slow-tests follow-ups; [] when the file is missing or does not parse (R-26)."""
    try:
        return json.loads(slow_tests_path(team).read_text())
    except (OSError, ValueError):
        return []
