import glob
import os

_GLOB = "*?["   # the characters that make a shell word a pattern the shell expands before the command runs


def glob_matches(word, cwd):
    """The words the shell hands on for the path `word`, read against cwd, once its pattern is matched against the
    filesystem: [word] when it holds no *, ? or [, or when it is relative with cwd unknown (there is no folder to read
    it in); else the paths it matches, written as the pattern is (relative to cwd for a relative one), [] when none.
    The order is the code points', not the shell's locale order, so a caller never takes a match's place in the list
    as meaning anything."""
    if not any(g in word for g in _GLOB):
        return [word]
    path = os.path.expanduser(word)
    if os.path.isabs(path):
        return sorted(glob.glob(path))
    if cwd is None:
        return [word]
    return sorted(glob.glob(path, root_dir=cwd))
