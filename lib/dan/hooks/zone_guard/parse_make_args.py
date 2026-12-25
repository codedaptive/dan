import os
import re

from dan.hooks.zone_guard.resolve import resolve

_MAKE_PRINT_ONLY = {"-n", "--dry-run", "--just-print", "--recon", "-q", "--question"}
_MAKE_LONG_VALUED = {"--file", "--makefile", "--include-dir"}
_MAKE_SHORT_VALUED = "foWIC"
_MAKE_SHORT_OPTIONAL = "jl"
MAKE_VAR_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\+|\?|!|:{1,3})?=(.*)$")


def _make_short_option(args: list[str], i: int) -> tuple[str | None, str | None, int]:
    """Read the single-dash cluster args[i] as getopt does: the letter that takes a value, its value and the words
    consumed. The value is the rest of the word or, when that is empty, the next word (for -j and -l only a number).
    The letter is None when none takes a value, and the width is 0 when args[i] is no cluster."""
    a = args[i]
    if len(a) < 2 or a[0] != "-" or a[1] == "-":
        return None, None, 0
    k = next((k for k, c in enumerate(a) if c in _MAKE_SHORT_VALUED + _MAKE_SHORT_OPTIONAL), None)
    if k is None:
        return None, None, 1
    if a[k + 1:]:
        return a[k], a[k + 1:], 1
    following = args[i + 1:i + 2]
    if following and (a[k] in _MAKE_SHORT_VALUED or following[0].isdigit()):
        return a[k], following[0], 2
    return a[k], None, 1


def _make_start_dir(ctx, args: list[str], cwd: str | None) -> str | None:
    """Use the lane worktree for unknown cwd unless a directory option is present."""
    if cwd is None and not any(a.startswith("--directory") or _make_short_option(args, i)[0] == "C"
                               for i, a in enumerate(args)):
        cwd = ctx.SWT
    return cwd


def _make_dir_arg(args: list[str], i: int) -> tuple[str | None, int]:
    """Return the directory and words consumed, or (None, 0) if no form matches."""
    a = args[i]
    if a == "--directory" and i + 1 < len(args):
        return args[i + 1], 2
    if a.startswith("--directory="):
        return a.split("=", 1)[1], 1
    letter, folder, width = _make_short_option(args, i)
    return (folder, width) if letter == "C" and folder is not None else (None, 0)


def _make_option_width(args: list[str], i: int) -> int:
    """Return the option's word count, or zero, so arguments are not treated as targets."""
    a = args[i]
    if a in _MAKE_LONG_VALUED and i + 1 < len(args):
        return 2
    return _make_short_option(args, i)[2] or int(a.startswith("-"))


def parse_make_args(ctx, args: list[str], cwd: str | None) -> tuple[str | None, dict[str, str], list[str]] | None:
    """Return directory, command-line variables and targets, or None for a recognized print-only flag.

    Resolve successive directory options against the directory reached so far; a relative one read from an unknown
    directory leaves it unknown (None).
    """
    mdir, vars_, targets, i = _make_start_dir(ctx, args, cwd), {}, [], 0
    while i < len(args):
        a = args[i]
        folder, taken = _make_dir_arg(args, i)
        if taken:
            known = mdir is not None or os.path.isabs(ctx.expand(folder))
            mdir = resolve(ctx, folder, mdir) if known else None
            i += taken; continue
        if a in _MAKE_PRINT_ONLY:
            return None
        width = _make_option_width(args, i)
        if width:
            i += width; continue
        m = MAKE_VAR_RE.match(a)
        if m:
            vars_[m.group(1)] = m.group(3); i += 1; continue
        targets.append(a); i += 1
    return mdir, vars_, targets
