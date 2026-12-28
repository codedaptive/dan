import re

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets


_SETTERS = ("read", "mapfile", "readarray", "getopts", "let")
_NAME_OPTIONS = {"printf": re.compile(r"-v"), "wait": re.compile(r"-[fn]*p")}


def _read_names(args: list[str]) -> list[str]:
    names = []
    words = iter(args)
    for word in words:
        if word == "--":
            break
        if word == "-" or not word.startswith("-"):
            names.append(word)
            break
        for i, letter in enumerate(word[1:], 1):
            if letter not in "adinNptu":
                continue
            value = word[i + 1:] or next(words, None)
            if letter == "a" and value is not None:
                names.append(value)
            break
    names.extend(words)
    return names


def _set_array(args: list[str]) -> list[str]:
    i = 0
    while i < len(args):
        word = args[i]
        if word in ("-", "--", "+") or not word.startswith(("-", "+")):
            break
        i += 2 if "o" in word else 1
        if "A" in word:
            return args[i:i + 1]
    return []


def _zparseopts(args: list[str]) -> list[str]:
    names = []
    i = 0
    while i < len(args) and args[i].startswith("-"):
        option = args[i]
        i += 1
        if option in ("-", "--"):
            break
        if option.startswith(("-a", "-A", "-v")):
            if option[2:]:
                names.append(option[2:])
            else:
                names.extend(args[i:i + 1])
                i += 1
    names.extend(spec.rpartition("=")[2] for spec in args[i:] if "=" in spec)
    return names


_ARRAY_SETTERS = {"set": _set_array, "zparseopts": _zparseopts}


def setter_names(command: str, args: list[str]) -> list[str]:
    if command in _ARRAY_SETTERS:
        return _ARRAY_SETTERS[command](args)
    if command == "let":
        return arithmetic_targets(["((", *args])
    if command in ("for", "select"):
        return args[:1]
    if command == "getopts":
        return args[1:2]
    if command == "read":
        return _read_names(args)
    if command in _NAME_OPTIONS:
        return [flag[found.end():] or arg for flag, arg in zip(args, [*args[1:], ""])
                if (found := _NAME_OPTIONS[command].match(flag))]
    declared = declared_pairs([command, *args])
    if declared is not None:
        return [name.removesuffix("+") for name, _, _ in declared]
    return args if command in _SETTERS else []
