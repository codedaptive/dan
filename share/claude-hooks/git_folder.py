"""The folder a git command writes in, from its `-C <dir>` options; harness_guard/part_target.py uses it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_globals import git_globals


def git_folder(words, folder, resolve):
    """The folder a git command writes in: each `-C <dir>` among git's global options (git_globals), in turn,
    resolved against the one before it with the caller's `resolve(path, cwd)`. Any other command, or git without -C,
    runs in `folder`."""
    if not words or os.path.basename(words[0]) != "git":
        return folder
    for chdir in git_globals(words, {})[0]:
        folder = resolve(chdir, folder)
    return folder
