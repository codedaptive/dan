import re

from dan.hooks.zone_guard.writer_options import writer_options


def _perl_inplace_files(args: list[str]) -> list[str]:
    inplace = False
    has_script = False
    rest = []
    words = iter(args)
    for word in words:
        if word == "--":
            rest.extend(words)
            break
        if not word.startswith("-"):
            rest.append(word)
            continue
        switch = re.search(r"[IMmFxVCdDeEi]", word)
        if not switch or switch.group() not in "eEi":
            continue
        if switch.group() == "i":
            inplace = True
            continue
        has_script = True
        if switch.end() == len(word):
            next(words, None)
    if not inplace:
        return []
    return rest if has_script else rest[1:]


def sed_perl_inplace_files(cmd: str, args: list[str]) -> list[str]:
    if cmd == "perl":
        return _perl_inplace_files(args)
    inplace = False
    has_script = False
    operands = []
    for key, value in writer_options(cmd, args):
        if key in ("i", "I", "in-place"):
            inplace = True
        elif key in ("e", "f"):
            has_script = True
        elif key == "operand" and value:
            operands.append(value)
    if not inplace:
        return []
    return operands if has_script else operands[1:]
