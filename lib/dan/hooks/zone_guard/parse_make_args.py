import re


from dan.hooks.zone_guard.resolve import resolve

_MAKE_PRINT_ONLY = {"-n", "--dry-run", "--just-print", "--recon", "-q", "--question"}
_MAKE_ARG_OPTIONS = {"-o", "-W", "-I", "--include-dir"}
_MAKE_VAR_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\+?[:?]?=(.*)$")


def _make_start_dir(ctx, args: list[str], cwd: str | None) -> str | None:
    """Use the lane worktree for unknown cwd unless a directory option is present."""
    if cwd is None and not any(a == "-C" or a.startswith("-C") or a.startswith("--directory") for a in args):
        cwd = ctx.SWT   # unknown folder: judge it as the lane's own worktree
    return cwd


def _make_option_value(args: list[str], i: int, short: str, *longs: str) -> tuple[str | None, int]:
    """Return the option's value and words consumed, or (None, 0) if no form matches."""
    a = args[i]
    if a in (short, *longs) and i + 1 < len(args):
        return args[i + 1], 2
    if a.startswith(tuple(f"{name}=" for name in longs)):
        return a.split("=", 1)[1], 1
    if a.startswith(short) and len(a) > 2:
        return a[2:], 1
    return None, 0


def _make_option_width(args: list[str], i: int) -> int:
    """Return the option's word count, or zero, so arguments are not treated as targets."""
    a = args[i]
    if a in _MAKE_ARG_OPTIONS and i + 1 < len(args):
        return 2
    if a in ("-j", "-l") and i + 1 < len(args) and args[i + 1].isdigit():
        return 2
    if a.startswith("-"):
        return 1
    return 0


def parse_make_args(ctx, args: list[str], cwd: str | None, envs: dict[str, str]
                    ) -> tuple[str | None, dict[str, str], list[str], list[str]] | None:
    """Return directory, variables, targets and the makefiles named, or None for a recognized print-only flag.

    Resolve successive directory options against the directory reached so far, and each makefile against the last
    one, since make changes directory before it reads any. A makefile `-` is /dev/stdin.
    """
    mdir, vars_, targets, makefiles, i = _make_start_dir(ctx, args, cwd), dict(envs), [], [], 0
    while i < len(args):
        a = args[i]
        folder, taken = _make_option_value(args, i, "-C", "--directory")
        if taken:
            mdir = resolve(ctx, folder, mdir); i += taken; continue
        makefile, taken = _make_option_value(args, i, "-f", "--file", "--makefile")
        if taken:
            makefiles.append(makefile); i += taken; continue
        if a in _MAKE_PRINT_ONLY:
            return None
        width = _make_option_width(args, i)
        if width:
            i += width; continue
        m = _MAKE_VAR_RE.match(a)
        if m:
            vars_[m.group(1)] = m.group(2); i += 1; continue
        targets.append(a); i += 1
    return mdir, vars_, targets, ["/dev/stdin" if f == "-" else resolve(ctx, f, mdir) for f in makefiles]
