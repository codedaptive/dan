import glob
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout

_GLOB = "*?["   # the characters that make a shell word a pattern the shell expands before the command runs


def glob_matches(word, cwd):
    """The words the shell hands on for the path `word`, read against cwd, once its pattern is matched against the
    filesystem: [word] when it holds no *, ? or [, or when it is relative with cwd unknown (there is no folder to read
    it in); else the paths it matches, written as the pattern is (relative to cwd for a relative one), [] when none.
    A `**` component matches any number of folders, as zsh (the Bash tool's shell) reads `**/`; where bash reads it
    as `*`, the matches are a superset of the shell's, so a judged write is never one the shell would not make.
    The order is the code points', not the shell's locale order, so a caller never takes a match's place in the list
    as meaning anything. zone_guard (write_target.py, check_copy.py) and harness_guard/placed.py use it."""
    if not any(g in word for g in _GLOB):
        return [word]
    path = os.path.expanduser(word)
    if os.path.isabs(path):
        return sorted(glob.glob(path, recursive=True))
    if cwd is None:
        return [word]
    return sorted(glob.glob(path, root_dir=cwd, recursive=True))
