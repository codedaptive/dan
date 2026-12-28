import math
from collections.abc import Mapping

from dan.paths.env_name import env_name

DEFAULT = 1200.0


def silence_limit(env: Mapping[str, str]) -> float:
    """CODETEAM_XCODEBUILD_SILENCE in seconds; unset, not a number, not finite or not above 0: the default."""
    try:
        value = float(env.get(env_name("CODETEAM_XCODEBUILD_SILENCE"), DEFAULT))
    except ValueError:
        return DEFAULT
    return value if math.isfinite(value) and value > 0 else DEFAULT
