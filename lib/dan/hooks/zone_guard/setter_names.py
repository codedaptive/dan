import re
from collections.abc import Mapping

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.mapfile_operand import mapfile_operand
from dan.hooks.zone_guard.no_quotes import NO_QUOTES


_MAPFILE_COMMANDS = ("mapfile", "readarray")
_SETTERS = ("read", *_MAPFILE_COMMANDS, "getopts", "let")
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


def _zsh_read_operands(args: list[str]) -> list[str]:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        word = args[i]
        i += 1
        if word in ("-", "--"):
            break
        option = word[1:].lstrip("rszpqAclneE")
        if not option:
            continue
        if option[0] not in "dutk":
            return []
        if option in ("d", "u"):
            i += 1
        elif option in ("t", "k") and i < len(args) and args[i][:1].isdigit():
            i += 1
    return args[i:]


def _read_targets(args: list[str]) -> list[str]:
    names = _read_names(args)
    seen = set(names)
    operands = _zsh_read_operands(args)
    if operands:
        operands.insert(0, operands[0].partition("?")[0])
    for name in operands:
        if name not in seen and (
            name.partition("[")[0].isidentifier() or any(char in name for char in "$`*?[")
        ):
            names.append(name)
            seen.add(name)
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


_ARRAY_SETTERS = {
    "set": _set_array,
    "zparseopts": _zparseopts,
}
_LOOPS = ("for", "select")


def is_setter(command: str) -> bool:
    return (command in _SETTERS or command in _NAME_OPTIONS
            or command in _ARRAY_SETTERS or command in _LOOPS)


def setter_names(command: str, args: list[str], whole: Mapping[str, bool] = NO_QUOTES) -> list[str]:
    if command in _MAPFILE_COMMANDS:
        return mapfile_operand(args, whole)
    if command in _ARRAY_SETTERS:
        return _ARRAY_SETTERS[command](args)
    if command == "let":
        return arithmetic_targets(["((", *args])
    if command in _LOOPS:
        return args[:1]
    if command == "getopts":
        return args[1:2]
    if command == "read":
        return _read_targets(args)
    if command in _NAME_OPTIONS:
        return [flag[found.end():] or arg for flag, arg in zip(args, [*args[1:], ""])
                if (found := _NAME_OPTIONS[command].match(flag))]
    declared = declared_pairs([command, *args])
    if declared is not None:
        return [name.removesuffix("+") for name, _, _ in declared]
    return []
