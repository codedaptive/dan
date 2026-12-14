def lane_session(ctx):
    """Any codeteam lane, a whole-repo one too (aimodel's data, training, testing):
    the compaction and note hooks apply."""
    return bool(ctx.SWT) and bool(ctx.LANE)
