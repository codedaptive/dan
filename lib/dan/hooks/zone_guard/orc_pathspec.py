"""The folder or file a git pathspec names, for the orchestrator's check of git rm, mv, restore,
checkout and stash push (D587: any write or removal that would change a file inside a code package
folder is refused; exclude pathspecs are not writes).

Magic is read in its long form (`:(top,glob)crates/*`) and its short form (`:/crates`, `:!x`,
`:^x`). `top` makes the base the repository top. A pattern with a glob character, plain or with
`glob` magic, is cut to its literal folder prefix, which holds everything it can match (git's
default matching lets `*` cross `/`, so `crates/*/main.rs` can name crates/cli/src/main.rs);
`literal` paths and paths with no glob character are taken as written.
Other magic words (icase, attr) do not change which folder is named. Reads only the filesystem: symlinks
and whether .git exists at or above cwd.
"""
import os

from dan.hooks.words.git_top import git_top
from dan.hooks.zone_guard.glob_chars import GLOB_CHARS
from dan.hooks.zone_guard.pathspec_magic import pathspec_magic


def orc_pathspec(ctx, arg: str, cwd: str, *, top: str | None = None) -> str | None:
    """The absolute real path arg names when git runs in cwd, or None for exclude magic. For a
    pattern (not literal magic) it is the folder before the first glob character (the base when
    there is none). `top` magic starts at top when it is given, else at the repository top above cwd."""
    magic, path = pathspec_magic(arg)
    if "exclude" in magic:
        return None
    real_cwd = ctx.ports.files.realpath(cwd)
    base = (top or git_top(ctx, real_cwd)) if "top" in magic else real_cwd
    cut = min((path.find(c) for c in GLOB_CHARS if c in path), default=len(path))
    if "literal" not in magic and cut < len(path):
        path = path[:cut].rpartition("/")[0]
    if not magic:
        path = ctx.expand(path)
    return ctx.ports.files.realpath(os.path.join(base, path)) if path else base
