import re


_SCRIPT_OPTIONS = ("-e", "-f", "--expression")


def _has_script(cmd, args):
    if cmd == "perl":
        return any(a in _SCRIPT_OPTIONS or (a.startswith("-") and "e" in a[1:]) for a in args)
    return any(a in (*_SCRIPT_OPTIONS, "--file") or a.startswith(("-e", "-f", "--expression=", "--file=")) for a in args)


def _inplace(cmd, args):
    if cmd != "perl" and any(a == "--in-place" or a.startswith("--in-place=") for a in args):
        return True
    return any(re.fullmatch(r"-[a-zA-Z]*i\S*", a) for a in args)


def sed_perl_inplace_files(cmd: str, args: list[str]) -> list[str]:
    if not _inplace(cmd, args):
        return []
    rest = []
    words = iter(args)
    options = _SCRIPT_OPTIONS if cmd == "perl" else (*_SCRIPT_OPTIONS, "--file")
    for a in words:
        if a in options or (cmd == "perl" and a.startswith("-") and a.endswith("e")):
            next(words, None)
        elif a and not a.startswith("-"):
            rest.append(a)
    return rest if _has_script(cmd, args) else rest[1:]
