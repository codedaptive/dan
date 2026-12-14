import os


def resolve(ctx, p, cwd):
    p = ctx.expand(str(p))
    if not os.path.isabs(p):
        p = os.path.join(cwd, p)
    return ctx.ports.files.realpath(os.path.normpath(p))
