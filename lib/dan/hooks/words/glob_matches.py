import fnmatch
import os
from itertools import count, islice

from dan.hooks.words.glued_tilde import glued_tilde


_GLOB = "*?["   # the characters that make a shell word a pattern the shell expands before the command runs
# The most files a recursive (`**`) pattern may match, and the most folders its walk may read, before the guards stop
# reading it and refuse the word: a pattern that names more files, or must read more folders to find out (a
# `touch ~/**/nomatch*` walks all of home and matches nothing), cannot be judged in a hook's time, and a refusal is
# the safe reading of it. Both are read when glob_matches runs.
GLOB_CAP = 1000
FOLDER_CAP = 10000


class _PastFolders(Exception):
    """The walk read more than FOLDER_CAP folders."""


def glob_matches(ctx, word, cwd):
    """The words the shell hands on for the path `word`, read against cwd, once its pattern is matched against the
    filesystem: [word] when it holds no *, ? or [, or when it is relative with cwd unknown (there is no folder to read
    it in); else the paths it matches, written as the pattern is (relative to cwd for a relative one), [] when none.
    A pattern with a `**` component whose walk passes a cap stops there and gives a str (not a list) naming the cap
    it passed, which its callers refuse: "matches more than GLOB_CAP files", or "walks more than FOLDER_CAP folders"
    (every folder the walk reads counts, whether or not anything in it matches). A `**` component matches any number of
    folders, as zsh (the Bash tool's shell) reads `**/`, hidden ones and symlinked ones left out (zsh's `**/` follows
    no links, so a link out of the tree or back up it adds nothing), so the matches are zsh's, plus the folder itself (`./` for cwd) when a trailing `**/` matches zero
    folders: zsh does not list it, it is an extra write target judged inside that folder, and can only refuse more. Bash reads `**` as
    `*`, which follows a symlinked folder one level deep; the walk does not, so it is not a superset of bash's
    matches there. The order is the code points', not the shell's locale order, so a caller never takes a match's
    place in the list as meaning anything. zone_guard (write_target.py, check_copy.py, literal_paths.py, scratch_folders.py) and harness_guard/placed.py
    use it."""
    if not any(g in word for g in _GLOB):
        return [word]
    path = ctx.expand(word)
    if cwd is None and not os.path.isabs(path):
        return [word]
    if "**" not in path.split(os.sep):
        return _placed(ctx.ports.files.glob(path, root_dir=None if os.path.isabs(path) else cwd))
    try:
        found = list(islice(_walk(ctx, path, cwd, count(1)), GLOB_CAP + 1))
    except _PastFolders:
        return f"walks more than {FOLDER_CAP} folders"
    return f"matches more than {GLOB_CAP} files" if len(found) > GLOB_CAP else _placed(found)


def _placed(matches):
    return sorted(glued_tilde(m) for m in matches)


def _walk(ctx, path, cwd, visits):
    """The paths the recursive pattern `path` matches, as written (relative to cwd for a relative one), lazily, so the
    caller stops the walk at its cap; `visits` numbers each folder read, and the walk raises _PastFolders past
    FOLDER_CAP."""
    parts = path.split(os.sep)
    start = os.sep if os.path.isabs(path) else ""
    return _expand(ctx, start, [p for p in parts[:-1] if p] + parts[-1:], cwd, visits)


def _expand(ctx, written, parts, cwd, visits):
    """The paths under the matched path `written` that the components `parts` match; a last empty component (a
    trailing `/`) keeps folders only, as the shell does, written with a trailing `/` (`./` for cwd itself)."""
    real = os.path.join(cwd or "", written) if written else cwd
    if not parts:
        yield written
    elif parts[0] == "":
        yield from [os.path.join(written or ".", "")] if ctx.isdir(real) else []
    elif parts[0] == "**":
        for sub in _folders(ctx, real, visits):
            yield from _expand(ctx, _join(written, sub), parts[1:], cwd, visits)
        yield from [] if parts[1:] else (_join(written, f) for f in _files(ctx, real, visits))
    else:
        yield from _named(ctx, written, real, parts, cwd, visits)


def _named(ctx, written, real, parts, cwd, visits):
    """The paths under `written` (the folder `real`) whose next component matches parts[0], a pattern or a name, and
    whose rest matches parts[1:]."""
    head, rest = parts[0], parts[1:]
    for name in fnmatch.filter(_names(ctx, real, head, visits), head) if any(g in head for g in _GLOB) else [head]:
        child = _join(written, name)
        if not rest and ctx.lexists(os.path.join(cwd or "", child)):
            yield child
        elif rest and ctx.isdir(os.path.join(cwd or "", child)):
            yield from _expand(ctx, child, rest, cwd, visits)


def _folders(ctx, real, visits):
    """`real` ("" for itself) and every folder below it, relative to it, hidden and symlinked folders left out; each
    one read counts against FOLDER_CAP."""
    for top, dirs, _ in ctx.ports.files.walk(real):
        _visit(visits)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not ctx.islink(os.path.join(top, d)))
        yield os.path.relpath(top, real) if top != real else ""


def _files(ctx, real, visits):
    """Every entry below `real` that is not a folder _folders walks (files, and links to folders), relative to it, as
    a last `**` matches them; hidden ones left out."""
    for sub in _folders(ctx, real, visits):
        folder = os.path.join(real, sub)
        for name in sorted(ctx.ports.files.list_folder(folder)):
            entry = os.path.join(folder, name)
            if not name.startswith(".") and (ctx.islink(entry) or not ctx.isdir(entry)):
                yield os.path.join(sub, name)


def _names(ctx, real, pattern, visits):
    """The entries of the folder `real` a component `pattern` may match: hidden ones only for a pattern led by `.`;
    the read counts against FOLDER_CAP."""
    _visit(visits)
    try:
        entries = ctx.ports.files.list_folder(real)
    except OSError:
        return []
    return entries if pattern.startswith(".") else [e for e in entries if not e.startswith(".")]


def _join(written, name):
    """`name` under the written path `written` ("" for cwd itself, as `name` "" is `written` itself)."""
    return os.path.join(written, name) if written and name else written or name


def _visit(visits):
    """Count one folder read; past FOLDER_CAP, stop the walk."""
    if next(visits) > FOLDER_CAP:
        raise _PastFolders
