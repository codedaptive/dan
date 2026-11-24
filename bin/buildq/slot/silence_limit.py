from collections.abc import Mapping
import math

# moot runs its tests under moot-test-idle-watch 900 (Orc #14857), and this watch must never end a build before that
# caller's watch does (Orc #14860), so the default sits strictly above 900; the 300 s margin covers moot's decision lag
# (one ps run, up to 10 s, plus its report and kill grace). It is still far under the 45+ min hang seen (moot
# validate-run, scheme MootTest-moot-mgr-validation), and above every whole test step in docs/reports/slow-16.md and
# slow-17.md (the longest 722 s, slow-16 section 1), so a normal run is never silent that long.
DEFAULT = 1200.0


def silence_limit(env: Mapping[str, str]) -> float:
    """CODETEAM_XCODEBUILD_SILENCE in seconds; unset, not a number, not finite or not above 0: the default."""
    try:
        value = float(env.get("CODETEAM_XCODEBUILD_SILENCE", DEFAULT))
    except ValueError:
        return DEFAULT
    return value if math.isfinite(value) and value > 0 else DEFAULT
