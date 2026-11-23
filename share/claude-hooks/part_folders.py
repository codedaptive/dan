"""The folder each part of a compound shell command runs in, following its `cd`s; harness_guard/refusal.py and
harness_guard/part_target.py use it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from command_words import command_words
from redirects import redirects

_PIPES = {"|", "|&"}
_LIST_ENDS = {";", "&"}


def part_folders(parts, cwd, home, resolve):
    """Each (seg, words, sep) of `parts`, `sep` the separator after the part, as (seg, words, folder): the folder it
    runs in, from `cwd`. A cd is taken to run and succeed, so it moves the parts after it, except:
    - a cd in a pipeline (`|` or `|&` before or after it) runs in a subshell and moves nothing;
    - after a part ending in `&` the folder goes back to where its and-or list (the parts since the last `;` or `&`)
      started, since bash runs that list in the background;
    - after `cd X ||`, the parts joined by `||`, `|` or `|&` (a pipeline binds tighter than `||`) up to the first part
      ending otherwise run only if the cd failed: they
      are judged in the folder before the cd, a cd among them moves nothing, and the parts after them run in X.
    A cd's dirs are its words apart from options and redirects (`2>&1`, `> /dev/null`). Its folder: `home` with no dir;
    unchanged for `cd -` (OLDPWD is not tracked); else its last dir, resolved against the folder the cd ran in with the
    caller's `resolve(path, cwd)`."""
    # held: X of a `cd X ||` while the parts that run only if it failed are judged
    folder, start, before, held = cwd, cwd, ";", None
    for seg, words, sep in parts:
        if before in _LIST_ENDS:
            start = folder
        yield seg, words, folder
        if held is not None:
            folder, held = (folder, held) if sep == "||" or sep in _PIPES else (held, None)
        elif before not in _PIPES and sep not in _PIPES and \
                (new := _cd_folder(words, folder, home, resolve)) is not None:
            folder, held = (folder, new) if sep == "||" else (new, None)
        if sep == "&":
            folder = start
        before = sep


def _cd_folder(words, folder, home, resolve):
    """The folder a `cd` part goes to from `folder`, or None when the part is not a cd. Only assignments may come
    before it; a cd behind a wrapper is not followed (`env cd X` and `nohup cd X` run cd as a program in a child
    process, which moves nothing)."""
    plain = redirects(words)[0]
    args = command_words(plain)[1]
    if args[:1] != ["cd"] or not all("=" in w for w in plain[:len(plain) - len(args)]):
        return None
    dirs = [a for a in args[1:] if a == "-" or not a.startswith("-")]
    if not dirs:
        return home
    return folder if dirs[-1] == "-" else resolve(dirs[-1], folder)
