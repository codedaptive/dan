from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.words.long_option import long_option
from dan.hooks.words.short_value import short_value
from dan.hooks.zone_guard.as_file import as_file

_BATCH_OPTIONS = ("--write-batch", "--only-write-batch")
_WRITE_OPTIONS = ("--backup-dir", "--log-file", "--temp-dir", "--partial-dir", *_BATCH_OPTIONS)
_NAMES = (*_WRITE_OPTIONS, "--backup", "--partial")
_SHORT_WITH_VALUE = "BefMT@"


def _write_option(arg: str) -> tuple[str | None, list[str] | None]:
    """The full long name of the write option in `arg` (None when it holds none), and the readings of the value glued
    to it (None when the value is the next word). A long option may be shortened to a prefix that names one entry of
    `_NAMES`. A value glued to a short option is read as written and, when it starts with "=", without that "="."""
    if arg.startswith("--"):
        word, eq, value = arg.partition("=")
        name = long_option(word, _NAMES)
        return (name, [value] if eq else None) if name in _WRITE_OPTIONS else (None, None)
    letter, value = short_value(arg, _SHORT_WITH_VALUE)
    if letter != "T":
        return None, None
    if value is None:
        return "--temp-dir", None
    return "--temp-dir", [value, value[1:]] if value.startswith("=") else [value]


def split_rsync_writes(cmd: str, args: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """For rsync: each option before the first "--" whose value is a path rsync writes, as (`--opt=VALUE`, VALUE as a
    file), and `args` without those options and values. The label holds the option's full long name, also for a prefix
    of it and for `-T`, which is `--temp-dir` alone or in a cluster of short options. One option gives several writes
    when its value has several readings (_write_option), when a glued reading starts with "~", which the shell does not
    expand there (also given as "./VALUE"), and for a batch option, which also writes VALUE.sh. For any other command:
    no writes, and `args`."""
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
        for value in filter(None, [next(remaining, "")] if glued is None else glued):
            paths = [as_file(value)]
            if glued and value.startswith("~"):
                paths.append(glued_tilde(value))
            for suffix in ("", ".sh") if name in _BATCH_OPTIONS else ("",):
                writes.extend((f"{name}={value}{suffix}", path + suffix) for path in paths)
    return writes, rest
