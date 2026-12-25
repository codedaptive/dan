from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.as_file import as_file

_WRITE_OPTIONS = ("--backup-dir", "--log-file", "--temp-dir", "--partial-dir", "--write-batch", "--only-write-batch")
_SHORT_WITH_VALUE = "BefMT@"


def _write_option(arg: str) -> tuple[str | None, str | None]:
    """The long name of the write option in `arg` (None when it holds none), and the value glued to it (None when the
    value is the next word)."""
    if arg.startswith("--"):
        name, eq, value = arg.partition("=")
        return (name, value if eq else None) if name in _WRITE_OPTIONS else (None, None)
    if arg.startswith("-"):
        for index, letter in enumerate(arg[1:], 1):
            if letter in _SHORT_WITH_VALUE:
                return ("--temp-dir", arg[index + 1:] or None) if letter == "T" else (None, None)
    return None, None


def split_rsync_writes(cmd: str, args: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """For rsync: each option before the first "--" whose value is a path rsync writes, as (`--opt=VALUE`, VALUE as a
    file), and `args` without those options and values. `-T`, alone or ending a cluster of short options, is
    `--temp-dir`. A value glued to its option is given a second time as "./VALUE" when it starts with "~", which the
    shell does not expand there. For any other command: no writes, and `args`."""
    if cmd != "rsync":
        return [], args
    writes, rest = [], []
    remaining = iter(args)
    for arg in remaining:
        if arg == "--":
            rest.extend([arg, *remaining])
            break
        name, glued = _write_option(arg)
        if name is None:
            rest.append(arg)
            continue
        value = next(remaining, "") if glued is None else glued
        if value:
            writes.append((f"{name}={value}", as_file(value)))
        if glued and glued.startswith("~"):
            writes.append((f"{name}={glued}", glued_tilde(glued)))
    return writes, rest
