def in_lane_scratch(ctx, p):
    """True when p's real path is the lane's scratchpad/ or ledger/ or under them.
    realpath because not every caller resolves first (check_build_tool passes the
    hook's cwd): a symlink in the scratchpad must not stand for its target."""
    if not ctx.LANE_DIR:
        return False
    real = ctx.ports.files.realpath(p)
    return any(real == str(ctx.LANE_DIR / d) or real.startswith(str(ctx.LANE_DIR / d) + "/") for d in ("scratchpad", "ledger"))
