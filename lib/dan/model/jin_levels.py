import tomllib


def jin_levels(text: str) -> list[str] | None:
    try:
        levels = tomllib.loads(text).get("levels")
    except tomllib.TOMLDecodeError:
        return None
    if isinstance(levels, list) and all(isinstance(level, str) for level in levels):
        return levels
    return None
