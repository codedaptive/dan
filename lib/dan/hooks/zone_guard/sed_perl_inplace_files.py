import re


_SED_SCRIPT_OPTIONS = ("-e", "-f", "--expression", "--file")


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


def _sed_inplace(args: list[str]) -> bool:
    if any(a == "--in-place" or a.startswith("--in-place=") for a in args):
        return True
    return any(re.match(r"-[a-zA-Z]*i", a) for a in args)


def sed_perl_inplace_files(cmd: str, args: list[str]) -> list[str]:
    if cmd == "perl":
        return _perl_inplace_files(args)
    if not _sed_inplace(args):
        return []
    rest = []
    words = iter(args)
    for a in words:
        if a in _SED_SCRIPT_OPTIONS:
            next(words, None)
        elif a and not a.startswith("-"):
            rest.append(a)
    has_script = any(
        a in _SED_SCRIPT_OPTIONS or a.startswith(("-e", "-f", "--expression=", "--file="))
        for a in args
    )
    return rest if has_script else rest[1:]
