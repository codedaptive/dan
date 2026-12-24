import math
from collections.abc import Mapping

from dan.paths.env_name import env_name

# moot runs its tests under moot-test-idle-watch 900, and this watch must never end a build before that caller's watch
# does, so the default sits strictly above 900; the 300 s margin covers moot's decision lag (one ps run, up to 10 s,
# plus its report and kill grace). It is still far under the 45+ min hang seen (moot validate-run, scheme
# MootTest-moot-mgr-validation). docs/reports/slow-16.md and slow-17.md record no step that ran that long: the longest
# run took 722 s (slow-16 section 1); the steps counted at 950.5 s (slow-17) and 1390.5 s (slow-16) include 437 s and
# 852 s of queue wait.
DEFAULT = 1200.0


def silence_limit(env: Mapping[str, str]) -> float:
    """CODETEAM_XCODEBUILD_SILENCE in seconds; unset, not a number, not finite or not above 0: the default."""
    try:
        value = float(env.get(env_name("CODETEAM_XCODEBUILD_SILENCE"), DEFAULT))
    except ValueError:
        return DEFAULT
    return value if math.isfinite(value) and value > 0 else DEFAULT
