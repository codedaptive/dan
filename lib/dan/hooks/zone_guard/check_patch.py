from functools import partial
import os

from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.diff_folder_strict import diff_folder_strict
from dan.hooks.words.deny import deny
from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.glued_tilde import glued_tilde
from dan.hooks.zone_guard.patch_backups import patch_backups
from dan.hooks.zone_guard.patch_diff_names import patch_diff_names
from dan.hooks.zone_guard.refuse_nul_names import refuse_nul_names
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.stdin_file import PIPED
from dan.hooks.zone_guard.unplaced_word import unplaced_word
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused

_TAKES_VALUE = "BDdFgioprVxYz"
_LONG_VALUE = {"--prefix": "B", "--ifdef": "D", "--directory": "d", "--fuzz": "F", "--get": "g", "--input": "i",
               "--output": "o", "--strip": "p", "--reject-file": "r", "--version-control": "V", "--debug": "x",
               "--basename-prefix": "Y", "--suffix": "z", "--quoting-style": ""}
_LONG_ALL = (*_LONG_VALUE, "--backup", "--backup-if-mismatch", "--no-backup-if-mismatch", "--check", "--dry-run",
             "--context", "--remove-empty-files", "--ed", "--force", "--help", "--ignore-whitespace", "--forward",
             "--normal", "--reverse", "--quiet", "--silent", "--set-time", "--batch", "--unified", "--version",
             "--set-utc", "--posix")


def _option(opt, args, i):
    """The option word `opt` (args[i - 1]): its letter ("" for one taking no value or for --quoting-style), its
    value (None when it takes none, or none is left; a glued one read as glued_tilde does), and the index after it."""
    if opt.startswith("--"):
        name, eq, val = opt.partition("=")
        hit = long_option(name, _LONG_ALL)
        if hit not in _LONG_VALUE:
            return "", None, i
        letter, val = _LONG_VALUE[hit], glued_tilde(val) if eq else None
    else:
        k = next((k for k, c in enumerate(opt[1:], 1) if c in _TAKES_VALUE), None)
        if k is None:
            return "", None, i
        letter, val = opt[k], glued_tilde(opt[k + 1:]) or None
    if val is None and i < len(args):
        val, i = args[i], i + 1
    return letter, val, i


def _parse(args, expand):
    """The FILE operands of the patch command line `args` (after "--" every word), the other options' values by
    letter, the folder its -d/--directory values chain to (patch changes into each in turn before anything else, so
    each, `~` expanded by `expand`, is taken from the folder the one before set), and the first -d value the guard
    cannot place (unplaced_word), else None."""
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
        letter, val, i = _option(w, args, i)
        if letter == "d" and val is not None:
            folder = os.path.join(folder, expand(as_file(val)))
            unknown = unknown or (val if unplaced_word(val) else None)
        elif val is not None:
            vals.setdefault(letter, []).append(val)
    return files, vals, folder, unknown


def _paths(folder, words, cwd, strict):
    for word in words:
        path = os.path.join(folder, word)
        if not strict:
            if any(c in path for c in "\0$`"):
                continue
            if cwd is None and not os.path.isabs(path):
                continue
        yield path


def _diff_names(ctx, files, vals, folder, cwd, stdin, strict, guarded):
    """Every name patch_diff_names reads (under the last -p) from the diffs patch reads (each -i value but "-", read
    in `folder`; with no -i, the second FILE operand; `stdin` when there is neither or one is "-", refused when it is
    PIPED and `guarded`), and whether a source that counts could not be read: UNREAD, an unreadable path, or anything
    with no FILE operand. A source whose diffs give a name holding a NUL byte is refused, naming the source."""
    given = vals.get("i", []) or files[1:2]
    inputs = (v for v in given if v != "-")
    sources = [resolve(ctx, path, cwd) for path in _paths(folder, inputs, cwd, strict or guarded)]
    if not given or "-" in given:
        if guarded and stdin is PIPED:
            deny("patch reading a pipe the guard cannot read: use patch -i FILE or patch < FILE")
        sources.append(stdin)
    p = vals.get("p", [None])[-1]
    strip = int(p) if p is not None and p.isdigit() else None
    found = [patch_diff_names(ctx, s, strip) if s else None for s in sources]
    if strict:
        refuse_nul_names("patch", sources, found)
    unread = any(names is None and (s is not None or not files) for s, names in zip(sources, found))
    return [n for names in found if names for n in names], unread


def _writes(files, names, vals, strict):
    backed = files + names + vals.get("o", [])
    writes = [as_file(p) for p in backed + vals.get("r", [])] + patch_backups(backed, vals)
    if strict:
        hidden = next((p for p in writes if "$" in p or "`" in p), None)
        if hidden is not None:
            deny(f"patch writing `{hidden}`: a name holding `$` or a backtick, which patch takes as written")
    return writes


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
    files, vals, folder, unknown = _parse(args, ctx.expand)
    target = [_target(ctx, folder, unknown, cwd)]
    guarded = unread_diff_refused(ctx)
    strict = strict or (guarded and diff_folder_strict(ctx, target))
    if guarded and process:
        deny("patch with a process substitution: the guard cannot see what it reads or writes")
    if strict and (unknown is not None or (cwd is None and not os.path.isabs(folder))):
        deny("patch in an unknown folder" + (f" `{unknown}`" if unknown else ""))
    names, unreadable = _diff_names(ctx, files, vals, folder, cwd, stdin, strict, guarded)
    if guarded and unreadable:
        deny("patch: the guard cannot read the diff; use patch -i FILE; only the designer is exempt from diff "
             "inspection")
    _judge_paths(judge, folder, files, names, vals, cwd, strict, unreadable)


def _judge_paths(judge, folder, files, names, vals, cwd, strict, unreadable):
    for path in _paths(folder, _writes(files, names, vals, strict), cwd, strict):
        judge(path, cwd, "patch", literal=True)
    for path in _paths(folder, map(as_file, vals.get("i", [])), cwd, strict):
        judge(path, cwd, "patch")
    if folder or unreadable:
        for path in _paths("", [folder or "."], cwd, strict):
            judge(path, cwd, "patch")
