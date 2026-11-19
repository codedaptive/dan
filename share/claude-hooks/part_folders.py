"""The folder each part of a compound shell command runs in, following its `cd`s; harness-guard.py uses it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from command_words import command_words

PIPES = {"|", "|&"}


def part_folders(parts, cwd, home, resolve):
    """Each (seg, words, sep) of `parts`, `sep` the separator after the part, as (seg, words, folder): the folder it
    runs in, `cwd` until a `cd` part changes it for the parts after. bash runs a cd in a pipeline or the background
    in a subshell, so a cd with `|` or `|&` before it, or `|`, `|&` or `&` after it, changes nothing. A cd's new folder:
    `home` with no dir (bare, or options only), as the shell does; unchanged for `cd -` (OLDPWD is not tracked); else
    its last dir, resolved against the folder the cd ran in with the caller's `resolve(path, cwd)`. A cd is taken to
    succeed, so after `cd X ||` only the next part (it runs only if the cd failed) stays in the folder before the cd;
    the parts after it run in X."""
    folder, before, pending = cwd, "", None
    for seg, words, sep in parts:
        yield seg, words, folder
        ran_in, folder, pending = folder, pending or folder, None
        new = _cd_folder(words, ran_in, home, resolve)
        if new is not None and before not in PIPES and sep not in PIPES | {"&"}:
            if sep == "||":
                pending = new
            else:
                folder = new
        before = sep


def _cd_folder(words, folder, home, resolve):
    """The folder a `cd` part goes to from `folder`, or None when the part is not a cd."""
    args = command_words(words)
    if not args or args[0] != "cd":
        return None
    dirs = [a for a in args[1:] if a == "-" or not a.startswith("-")]
    if not dirs:
        return home
    return folder if dirs[-1] == "-" else resolve(dirs[-1], folder)
