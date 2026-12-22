from pathlib import Path

from dan.hooks.session import Session


def in_lane_scratch(ctx: Session, p: str | Path, dirs: tuple[str, ...] = ("scratchpad", "ledger")) -> bool:
    """True when p's real path is at or under a lane folder named in dirs.
    realpath because not every caller resolves first (check_build_tool passes the
    hook's cwd): a symlink in the scratchpad must not stand for its target."""
    if not ctx.LANE_DIR:
        return False
    realpath = ctx.ports.files.realpath
    real = Path(realpath(p))
    return any(real.is_relative_to(realpath(ctx.LANE_DIR / d)) for d in dirs)
