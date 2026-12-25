from dan.hooks.zone_guard.as_file import as_file

_WRITE_OPTIONS = ("--backup-dir", "--log-file", "--temp-dir", "--partial-dir")


def split_rsync_writes(cmd: str, args: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """For rsync: each option before the first "--" whose value is a path rsync writes, as (`--opt=VALUE`, VALUE as a
    file), from either its `--opt=VALUE` or its `--opt VALUE` form, and `args` without those options and values. For
    any other command: no writes, and `args`."""
    if cmd != "rsync":
        return [], args
    writes, rest = [], []
    remaining = iter(args)
    for arg in remaining:
        if arg == "--":
            rest.extend([arg, *remaining])
            break
        name, eq, value = arg.partition("=")
        if name not in _WRITE_OPTIONS:
            rest.append(arg)
            continue
        value = value if eq else next(remaining, "")
        if value:
            writes.append((f"{name}={value}", as_file(value)))
    return writes, rest
