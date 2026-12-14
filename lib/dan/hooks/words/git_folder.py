"""The folder a git command writes in, from its `-C <dir>` options; harness_guard/part_target.py uses it."""
import os

from dan.hooks.words.git_globals import git_globals
from dan.hooks.words.real_path import RealPath
from dan.hooks.words.shell_value import shell_value


def git_folder(words, folder, resolve):
    """The folder a git command writes in: each `-C <dir>` among git's global options (git_globals), in turn,
    resolved against the one before it with the caller's `resolve(path, cwd)`. Any other command, or git without -C,
    runs in `folder`. `words` come with their variables expanded by the caller; a folder that cannot be known (a -C
    value, or `folder`, still holding `$` or a backtick: shell_value) is returned as written, and no -C after it
    makes it known. A RealPath `folder` (a folder the caller's resolve gave) is known whatever its name holds, so
    -C is followed from it."""
    if not words or os.path.basename(words[0]) != "git":
        return folder
    for chdir in git_globals(words, {})[0]:
        if not isinstance(folder, RealPath) and shell_value(folder, {}) is None:
            break
        folder = chdir if shell_value(chdir, {}) is None else resolve(chdir, folder)
    return folder
