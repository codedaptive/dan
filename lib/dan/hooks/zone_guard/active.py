def active(ctx):
    """A zone lane: the fence, the zone brief and the subagent rule apply."""
    return bool(ctx.ZONE) and ctx.ZONE != "." and bool(ctx.SWT) and bool(ctx.LANE)
