from collections.abc import Mapping
import math

# moot runs its tests under moot-test-idle-watch 900, and this watch must never end a build before that caller's watch
# does, so the default sits strictly above 900; the 300 s margin covers moot's decision lag (one ps run, up to 10 s,
# plus its report and kill grace). It is still far under the 45+ min hang seen (moot validate-run, scheme
# MootTest-moot-mgr-validation). docs/reports/slow-16.md and slow-17.md record no step that ran that long: the longest
# whole test step took 950.5 s (slow-17, integration tests) and the longest run 722 s (slow-16 section 1).
DEFAULT = 1200.0


def silence_limit(env: Mapping[str, str]) -> float:
    """CODETEAM_XCODEBUILD_SILENCE in seconds; unset, not a number, not finite or not above 0: the default."""
    try:
        value = float(env.get("CODETEAM_XCODEBUILD_SILENCE", DEFAULT))
    except ValueError:
        return DEFAULT
    return value if math.isfinite(value) and value > 0 else DEFAULT
