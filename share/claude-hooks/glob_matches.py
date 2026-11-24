import fnmatch
import glob
import os
import sys
from itertools import islice

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout

_GLOB = "*?["   # the characters that make a shell word a pattern the shell expands before the command runs
# The most files a recursive (`**`) pattern may match before the guards stop reading it and refuse the word: a pattern
# that names more cannot be judged file by file in a hook's time, and a refusal is the safe reading of it.
GLOB_CAP = 1000


def glob_matches(word, cwd):
    """The words the shell hands on for the path `word`, read against cwd, once its pattern is matched against the
    filesystem: [word] when it holds no *, ? or [, or when it is relative with cwd unknown (there is no folder to read
    it in); else the paths it matches, written as the pattern is (relative to cwd for a relative one), [] when none;
    None when a pattern with a `**` component matches more than GLOB_CAP paths (the walk stops there), which its
    callers refuse. A `**` component matches any number of folders, as zsh (the Bash tool's shell) reads `**/`,
    hidden ones and symlinked ones left out (zsh's `**/` follows no links, so a link out of the tree or back up it
    adds nothing); where bash reads it as `*`, the matches are a superset of the shell's, so a judged write is never
    one the shell would not make. The order is the code points', not the shell's locale order, so a caller never
    takes a match's place in the list as meaning anything. zone_guard (write_target.py, check_copy.py) and
    harness_guard/placed.py use it."""
    if not any(g in word for g in _GLOB):
        return [word]
    path = os.path.expanduser(word)
    if cwd is None and not os.path.isabs(path):
        return [word]
    if "**" not in path.split(os.sep):
        return sorted(glob.glob(path, root_dir=None if os.path.isabs(path) else cwd))
    found = list(islice(_walk(path, cwd), GLOB_CAP + 1))
    return None if len(found) > GLOB_CAP else sorted(found)


def _walk(path, cwd):
    """The paths the recursive pattern `path` matches, as written (relative to cwd for a relative one), lazily, so the
    caller stops the walk at its cap."""
    parts = path.split(os.sep)
    start = os.sep if os.path.isabs(path) else ""
    return _expand(start, [p for p in parts[:-1] if p] + parts[-1:], cwd)


def _expand(written, parts, cwd):
    """The paths under the matched path `written` that the components `parts` match; a last empty component (a
    trailing `/`) keeps folders only, as the shell does."""
    real = os.path.join(cwd or "", written) if written else cwd
    if not parts:
        yield written
    elif parts[0] == "":
        yield from [written + os.sep] if os.path.isdir(real) else []
    elif parts[0] == "**":
        for sub in _folders(real):
            yield from _expand(_join(written, sub), parts[1:], cwd)
        yield from [] if parts[1:] else (_join(written, f) for f in _files(real))
    else:
        yield from _named(written, real, parts, cwd)


def _named(written, real, parts, cwd):
    """The paths under `written` (the folder `real`) whose next component matches parts[0], a pattern or a name, and
    whose rest matches parts[1:]."""
    head, rest = parts[0], parts[1:]
    for name in fnmatch.filter(_names(real, head), head) if any(g in head for g in _GLOB) else [head]:
        child = _join(written, name)
        if not rest and os.path.lexists(os.path.join(cwd or "", child)):
            yield child
        elif rest and os.path.isdir(os.path.join(cwd or "", child)):
            yield from _expand(child, rest, cwd)


def _folders(real):
    """`real` ("" for itself) and every folder below it, relative to it, hidden and symlinked folders left out."""
    for top, dirs, _ in os.walk(real, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not os.path.islink(os.path.join(top, d)))
        yield os.path.relpath(top, real) if top != real else ""


def _files(real):
    """Every entry below `real` that is not a folder _folders walks (files, and links to folders), relative to it, as
    a last `**` matches them; hidden ones left out."""
    for sub in _folders(real):
        folder = os.path.join(real, sub)
        for name in sorted(os.listdir(folder)):
            entry = os.path.join(folder, name)
            if not name.startswith(".") and (os.path.islink(entry) or not os.path.isdir(entry)):
                yield os.path.join(sub, name)


def _names(real, pattern):
    """The entries of the folder `real` a component `pattern` may match: hidden ones only for a pattern led by `.`."""
    try:
        entries = os.listdir(real)
    except OSError:
        return []
    return entries if pattern.startswith(".") else [e for e in entries if not e.startswith(".")]


def _join(written, name):
    """`name` under the written path `written` ("" for cwd itself, as `name` "" is `written` itself)."""
    return os.path.join(written, name) if written and name else written or name
