"""The dict items of a list; [] for anything that is not a list."""


def _dicts(items):
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []
