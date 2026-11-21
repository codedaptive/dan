import re

from zone_guard.config import SWT
from zone_guard.resolve import resolve

MAKE_PRINT_ONLY = {"-n", "--dry-run", "--just-print", "--recon", "-q", "--question"}
MAKE_ARG_OPTIONS = {"-f", "--file", "--makefile", "-o", "-W", "-I", "--include-dir"}
MAKE_VAR_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\+?[:?]?=(.*)$")


def make_start_dir(args: list[str], cwd: str | None) -> str | None:
    """Use the lane worktree for unknown cwd unless a directory option is present."""
    if cwd is None and not any(a == "-C" or a.startswith("-C") or a.startswith("--directory") for a in args):
        cwd = SWT   # unknown folder: judge it as the lane's own worktree
    return cwd


def make_dir_arg(args: list[str], i: int) -> tuple[str | None, int]:
    """Return the directory and words consumed, or (None, 0) if no form matches."""
    a = args[i]
    if a in ("-C", "--directory") and i + 1 < len(args):
        return args[i + 1], 2
    if a.startswith("--directory="):
        return a.split("=", 1)[1], 1
    if a.startswith("-C") and len(a) > 2:
        return a[2:], 1
    return None, 0


def make_option_width(args: list[str], i: int) -> int:
    """Return the option's word count, or zero, so arguments are not treated as targets."""
    a = args[i]
    if a in MAKE_ARG_OPTIONS and i + 1 < len(args):
        return 2
    if a in ("-j", "-l") and i + 1 < len(args) and args[i + 1].isdigit():
        return 2
    if a.startswith("-"):
        return 1
    return 0


def parse_make_args(args: list[str], cwd: str | None, envs: dict[str, str]) -> tuple[str | None, dict[str, str], list[str]] | None:
    """Return directory, variables and targets, or None for a recognized print-only flag.

    Resolve successive directory options against the directory reached so far.
    """
    mdir, vars_, targets, i = make_start_dir(args, cwd), dict(envs), [], 0
    while i < len(args):
        a = args[i]
        folder, taken = make_dir_arg(args, i)
        if taken:
            mdir = resolve(folder, mdir); i += taken; continue
        if a in MAKE_PRINT_ONLY:
            return None   # skip make checks for recognized dry-run and question flags
        width = make_option_width(args, i)
        if width:
            i += width; continue
        m = MAKE_VAR_RE.match(a)
        if m:
            vars_[m.group(1)] = m.group(2); i += 1; continue
        targets.append(a); i += 1
    return mdir, vars_, targets
