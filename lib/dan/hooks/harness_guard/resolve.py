import os

from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.words.real_path import RealPath


def resolve(ctx, p, cwd):
    """The real path `p` names from the folder `cwd`, as a RealPath: its leading `~` expanded first, so a quoted one (a
    stand-in, quoted_literal) names a folder called `~`, then its stand-ins turned back (literal_text), then joined,
    normalised and resolved, so a literal `{a,b}` folder that is a symlink is followed. Being a RealPath, a `$` or
    braces a stand-in turned back into leave it known (unknown(), folder_step)."""
    p = literal_text(ctx.expand(str(p)))
    if not os.path.isabs(p):
        p = os.path.join(cwd or ctx.cwd, p)
    return RealPath(ctx.ports.files.realpath(os.path.normpath(p)))
