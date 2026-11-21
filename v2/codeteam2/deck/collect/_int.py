"""_int: a JSON value when it is an int (a bool is not), else None."""


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None
