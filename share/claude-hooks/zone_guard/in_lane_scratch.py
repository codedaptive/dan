import os

from zone_guard.config import LANE_DIR


def in_lane_scratch(p):
    """True when p's real path is the lane's scratchpad/ or ledger/ or under them.
    realpath because not every caller resolves first (check_build_tool passes the
    hook's cwd): a symlink in the scratchpad must not stand for its target."""
    if not LANE_DIR:
        return False
    real = os.path.realpath(p)
    return any(real == str(LANE_DIR / d) or real.startswith(str(LANE_DIR / d) + "/") for d in ("scratchpad", "ledger"))
