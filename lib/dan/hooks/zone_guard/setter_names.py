import re

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets


_SETTERS = ("read", "mapfile", "readarray", "getopts", "let")
_READ_VALUES = ("-p", "-d", "-t", "-n", "-N", "-u", "-i")
_NAME_OPTIONS = {"printf": re.compile(r"-v"), "wait": re.compile(r"-[fn]*p")}


def setter_names(command: str, args: list[str]) -> list[str]:
    if command == "let":
        return arithmetic_targets(["((", *args])
    if command in ("for", "select"):
        return args[:1]
    if command == "getopts":
        return args[1:2]
    if command == "read":
        return [arg for flag, arg in zip(["", *args], args) if flag not in _READ_VALUES]
    if command in _NAME_OPTIONS:
        return [flag[found.end():] or arg for flag, arg in zip(args, [*args[1:], ""])
                if (found := _NAME_OPTIONS[command].match(flag))]
    declared = declared_pairs([command, *args])
    if declared is not None:
        return [name.removesuffix("+") for name, _, _ in declared]
    return args if command in _SETTERS else []
