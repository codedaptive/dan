from functools import partial
import os

from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.diff_folder_strict import diff_folder_strict
from dan.hooks.words.deny import deny
from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.patch_backups import patch_backups
from dan.hooks.zone_guard.patch_diff_names import patch_diff_names
from dan.hooks.zone_guard.patch_readings import patch_readings
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED
from dan.hooks.zone_guard.unplaced_word import unplaced_word
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused

_UNREAD = ("the guard cannot read the diff; use patch -i FILE or patch < FILE; "
           "only the designer is exempt from diff inspection")
_TAKES_VALUE = "BDdFgioprVxYz"
_LONG_VALUE = {"--prefix": "B", "--ifdef": "D", "--directory": "d", "--fuzz": "F", "--get": "g", "--input": "i",
               "--output": "o", "--strip": "p", "--reject-file": "r", "--version-control": "V", "--debug": "x",
               "--basename-prefix": "Y", "--suffix": "z", "--quoting-style": ""}
_LONG_ALL = (*_LONG_VALUE, "--backup", "--backup-if-mismatch", "--no-backup-if-mismatch", "--check", "--dry-run",
             "--context", "--remove-empty-files", "--ed", "--force", "--help", "--ignore-whitespace", "--forward",
             "--normal", "--reverse", "--quiet", "--silent", "--set-time", "--batch", "--unified", "--version",
             "--set-utc", "--posix")


def _option(opt, args, i, guarded):
    if opt.startswith("--"):
        name, eq, val = opt.partition("=")
        hit = long_option(name, _LONG_ALL)
        flags = "e" if hit == "--ed" else ""
        letter, val = _LONG_VALUE.get(hit), glued_tilde(val) if eq else None
    else:
        k = next((k for k, c in enumerate(opt[1:], 1) if c in _TAKES_VALUE), len(opt))
        flags = opt[1:k]
        letter, val = opt[k:k + 1] or None, glued_tilde(opt[k + 1:]) or None
    if guarded and "e" in flags:
        deny("patch -e: the guard cannot read an ed script; write the change with Edit")
    if letter is None:
        return "", None, i
    if val is None and i < len(args):
        val, i = args[i], i + 1
    return letter, val, i


def _parse(args, guarded):
    files, vals, folder, unknown, i = [], {}, "", None, 0
    while i < len(args):
        w = args[i]
        i += 1
        if w == "--":
            files += args[i:]
            break
        if not w.startswith("-"):
            files.append(w)
            continue
        letter, val, i = _option(w, args, i, guarded)
        if val is None:
            continue
        if letter == "d":
            folder = os.path.join(folder, as_file(val))
            unknown = unknown or (val if unplaced_word(val) else None)
        else:
            vals.setdefault(letter, []).append(val)
    return files, vals, folder, unknown


def _paths(folder, words, cwd, strict, guarded):
    for word in words:
        path = os.path.join(folder, word)
        if not strict:
            if "$" in path or "`" in path:
                if guarded:
                    deny(f"patch: cannot judge `{path}` holding `$` or a backtick; "
                         "write the path out with no $ or backtick (for example src/a.py)")
                continue
            if "\0" in path or (cwd is None and not os.path.isabs(path)):
                continue
        yield path


def _diff_names(ctx, files, vals, folder, cwd, stdin, strict, guarded):
    given = vals.get("i", []) or files[1:2]
    inputs = (v for v in given if v != "-")
    sources = [resolve(ctx, path, cwd) for path in _paths(folder, inputs, cwd, strict, guarded)]
    if not given or "-" in given:
        if guarded and stdin is PIPED:
            deny("patch reading a pipe: " + _UNREAD)
        sources.append(stdin)
    strips = vals.get("p", [])
    if guarded and any("$" in p or "`" in p for p in strips):
        deny("patch: cannot judge a strip count holding `$` or a backtick; use a literal strip count")
    strip = int(strips[-1]) if strips and strips[-1].isdigit() else None
    found = [patch_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict:
        refuse_nul_names("patch", sources, found)
    return [glued_tilde(n) for names in found if names for n in names], None in found


def _target(ctx, folder, unknown, cwd):
    path = ctx.expand(folder or ".")
    if unknown is not None or (cwd is None and not os.path.isabs(path)):
        return None
    return resolve(ctx, path, cwd)


def check_patch(ctx, args, cwd, stdin=None, process=False, *, judge=None, strict: bool = True) -> None:
    """Judge patch inputs and targets."""
    if judge is None:
        judge = partial(check_write, ctx)
    if args and all(w == "-v" or long_option(w, _LONG_ALL) in ("--help", "--version") for w in args):
        return
    guarded = unread_diff_refused(ctx)
    for reading in patch_readings(ctx, args):
        _check_reading(ctx, reading, cwd, stdin, process, judge, strict, guarded)


def _check_reading(ctx, args, cwd, stdin, process, judge, strict, guarded):
    files, vals, folder, unknown = _parse(args, guarded)
    strict = strict or (guarded and diff_folder_strict(ctx, [_target(ctx, folder, unknown, cwd)]))
    if guarded and process:
        deny("patch with a process substitution: the guard cannot see what it reads or writes; use patch -i FILE")
    if strict and (unknown is not None or (cwd is None and not os.path.isabs(folder))):
        deny("patch in an unknown folder" + (f" `{unknown}`" if unknown else "")
             + "; run it from a literal folder (cd <folder> && ...)")
    names, unreadable = _diff_names(ctx, files, vals, folder, cwd, stdin, strict, guarded)
    if guarded and unreadable:
        deny("patch: " + _UNREAD)
    _judge_paths(judge, folder, files, names, vals, cwd, strict, unreadable, guarded)


def _judge_paths(judge, folder, files, names, vals, cwd, strict, unreadable, guarded):
    backed = files + names + vals.get("o", [])
    writes = [as_file(p) for p in backed + vals.get("r", [])] + patch_backups(backed, vals)
    if strict:
        hidden = next((p for p in writes if "$" in p or "`" in p), None)
        if hidden is not None:
            deny(f"patch writing `{hidden}`: a name holding `$` or a backtick, which patch takes as written; "
                 "write the path out with no $ or backtick (for example src/a.py)")
    for path in _paths(folder, writes, cwd, strict, guarded):
        judge(path, cwd, "patch", literal=True)
    for path in _paths(folder, map(as_file, vals.get("i", [])), cwd, strict, guarded):
        judge(path, cwd, "patch")
    if folder or unreadable:
        for path in _paths("", [folder or "."], cwd, strict, guarded):
            judge(path, cwd, "patch")
