"""The folder each part of a compound shell command runs in, following its `cd`s; harness-guard.py uses it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from command_words import command_words


def part_folders(parts, cwd, home, resolve):
    """Each (seg, words) of `parts` with the folder it runs in: `cwd` until a `cd <dir>` part, then that dir
    (resolved against the folder before it with the caller's `resolve(path, cwd)`) for the parts after it. A `cd`
    with no dir (bare, or options only) goes to `home`, as the shell does; `cd -` (OLDPWD) is not tracked and leaves
    the folder as it is."""
    folder = cwd
    for seg, words in parts:
        yield seg, words, folder
        args = command_words(words)
        if not args or args[0] != "cd":
            continue
        dirs = [a for a in args[1:] if a == "-" or not a.startswith("-")]
        if not dirs:
            folder = home
        elif dirs[-1] != "-":
            folder = resolve(dirs[-1], folder)
