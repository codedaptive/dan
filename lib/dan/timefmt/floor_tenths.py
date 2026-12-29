"""Round a duration down to tenths of a second."""
import math


def floor_tenths(seconds: float) -> float:
    return math.floor(round(seconds, 9) * 10) / 10
