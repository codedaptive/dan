from dan.hooks.zone_guard.as_file import as_file
from dan.hooks.zone_guard.path_args import path_args
from dan.hooks.zone_guard.split_rsync_writes import split_rsync_writes


def _option(arg, letters):
    if arg.startswith("--"):
        name, eq, value = arg.partition("=")
        if name.startswith("--t") and "--target-directory".startswith(name):
            return "t", value if eq else None
    elif arg.startswith("-"):
        for index, letter in enumerate(arg[1:], 1):
            if letter in letters:
                return letter, arg[index + 1:] or None
    return None, None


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
