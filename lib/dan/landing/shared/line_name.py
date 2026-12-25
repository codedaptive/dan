def line_name(develop: str) -> str:
    """The line a develop branch serves: 1.x for develop-1.x, the whole name when it has no such prefix."""
    return develop.removeprefix("develop-")
