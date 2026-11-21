"""Whether motion runs: off with --no-motion, a non-empty NO_MOTION, or TERM=dumb."""
from collections.abc import Mapping


def enabled(no_motion: bool, environ: Mapping[str, str]) -> bool:
    return not (no_motion or environ.get("NO_MOTION") or environ.get("TERM") == "dumb")
