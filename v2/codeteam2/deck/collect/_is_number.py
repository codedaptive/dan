"""_is_number: whether a JSON value is a number (a bool is not)."""


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)
