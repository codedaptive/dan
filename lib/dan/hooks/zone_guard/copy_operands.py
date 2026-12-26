from dan.hooks.words.long_option import long_option
from dan.hooks.words.short_value import short_value
from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.split_rsync_writes import split_rsync_writes


def _option(arg, letters):
    if arg.startswith("--"):
        name, eq, value = arg.partition("=")
        if name != "--" and long_option(name, ("--target-directory",)):
            return "t", value if eq else None
        return None, None
    return short_value(arg, letters)


def copy_operands(cmd: str, args: list[str]) -> list[str]:
    if cmd not in ("cp", "mv", "install", "ln"):
        return path_args(split_rsync_writes(cmd, args)[1])
    letters = "Sgmot" if cmd == "install" else "St"
    words, target = [], []
    remaining = iter(args)
    for arg in remaining:
        if arg == "--":
            words.extend([arg, *remaining])
            break
        letter, value = _option(arg, letters)
        if letter is None:
            words.append(arg)
            continue
        if value is None:
            value = next(remaining, None)
        if letter == "t" and value is not None and not target:
            target.append(as_file(value))
    return path_args(words) + target
