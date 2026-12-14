"""_conf_num: a config value read as a finite number the way the runner reads it, else the default."""
import math


def _conf_num(value, default):
    """The runner's `num` (bin/codeteam-buildq): value as a finite float, else default. A numeric string reads as a
    number and true as 1.0, exactly as the runner reads queue.toml; a whole number too big for a float is the
    default too."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if math.isfinite(number) else default
