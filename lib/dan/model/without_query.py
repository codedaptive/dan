"""A location up to its first "?" or "#"."""


def without_query(location: str) -> str:
    return location.partition("?")[0].partition("#")[0]
