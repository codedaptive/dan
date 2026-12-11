"""A reading as a number: an int or finite float (not a bool), else None."""
import math


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None
