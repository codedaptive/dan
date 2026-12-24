import os

from dan.hooks.zone_guard.resolve import resolve


def link_path(ctx, p, cwd):
    """The path a plain rm or unlink of p removes: its parent folder resolved, as the kernel walks it, and the final
    component kept unfollowed. A word ending in "/" or a final "." or ".." is resolved as resolve does."""
    e = ctx.expand(str(p))
    if not os.path.isabs(e):
        e = os.path.join(cwd, e)
    name = os.path.basename(e)
    if name in ("", ".", ".."):
        return resolve(ctx, p, cwd)
    return os.path.join(ctx.ports.files.realpath(os.path.dirname(e)), name)
