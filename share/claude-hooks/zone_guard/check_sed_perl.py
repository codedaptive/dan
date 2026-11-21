import re

from zone_guard.check_write import check_write


def check_sed_perl(cmd, args, cwd):
    if cmd == "perl":
        inplace = any(re.fullmatch(r"-[a-zA-Z]*i\S*", a) for a in args)
    else:
        inplace = any(a == "--in-place" or re.fullmatch(r"-[a-zA-Z]*i\S*", a) for a in args)
    if not inplace:
        return
    has_e = any(a in ("-e", "-f", "--expression") or (cmd == "perl" and a.startswith("-") and "e" in a[1:]) for a in args)
    rest, i = [], 0
    while i < len(args):
        a = args[i]
        if a in ("-e", "-f", "--expression") or (cmd == "perl" and a.startswith("-") and a.endswith("e")):
            i += 2; continue
        if a.startswith("-") or a == "":
            i += 1; continue
        rest.append(a); i += 1
    if not has_e and rest:
        rest = rest[1:]   # the script
    for a in rest:
        check_write(a, cwd, f"{cmd} -i on")
