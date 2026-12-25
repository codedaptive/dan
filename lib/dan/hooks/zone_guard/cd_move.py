import os

from dan.hooks.zone_guard.cd_folder import cd_folder
from dan.hooks.zone_guard.literal_folder import literal_folder
from dan.hooks.zone_guard.runs_in_child import runs_in_child
from dan.hooks.zone_guard.unknown_folder import unknown_folder


def cd_move(ctx, args, prefix, cwd):
    r"""The folder the shell is in after a cd or pushd given the words `args`, behind the words `prefix` (the VAR= and
    wrappers strip_prefix dropped), run from `cwd`. Behind a wrapper that is a program (runs_in_child: env cd, nice
    cd, sudo cd) it runs in a child process and leaves the shell's folder as it is, `cwd`; behind a VAR=, `command`,
    `builtin`, `time`, noglob, nocorrect or `!` it moves the shell to its dir (home with none). A dir holding a variable
    or a backtick (literal_folder; xargs' stand-in `$XARGS_INPUT` among them), or a relative one from an unknown
    folder, gives None. Else several dirs leave the folder unknown (unknown_folder: refused in a lane session, else
    None): bash refuses such a cd and zsh reads two as a substitution. A literal dir (an escaped `\$` is a `$` in its
    name) has its braces expanded and, unless noglob turns globbing off, its pattern (cd_folder)."""
    if runs_in_child(prefix):
        return cwd
    dirs = [literal_folder(a) for a in args if not a.startswith("-")]
    if None in dirs:
        return None
    if len(dirs) > 1:
        return unknown_folder(ctx, " ".join(dirs))
    tgt = dirs[0] if dirs else str(ctx.HOME)
    if cwd is None and not os.path.isabs(tgt):
        return None
    return cd_folder(ctx, tgt, cwd, cwd, "noglob" not in map(os.path.basename, prefix))
