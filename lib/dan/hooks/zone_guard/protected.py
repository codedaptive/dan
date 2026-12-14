def protected(ctx, p):
    return any(p == r or p.startswith(r + "/") for r in ctx.PROTECTED)
