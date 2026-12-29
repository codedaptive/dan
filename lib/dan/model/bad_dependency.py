class BadDependency(Exception):
    """An unknown sibling, a cycle, or an edge added to a finished child."""

    exit_code = 3
