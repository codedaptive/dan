import math


def num(value, default: float) -> float:
    """A config or flag value as a finite number; anything else (a non-numeric string, a table, nan, inf, an integer
    too big for a float) is the default."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if math.isfinite(number) else default
