import os


def gitdir_of(ctx, path):
    d = path if ctx.isdir(path) else os.path.dirname(path) or "."
    while d and not ctx.isdir(d):
        d = os.path.dirname(d)
    from dan.model.errors import GitError
    try:
        return ctx.ports.git.git_dir(d), ctx.ports.git.root(d)
    except GitError:
        return "", ""
