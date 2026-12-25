import re

_ASSIGNED = re.compile(r"(?:^|\s)([A-Za-z_][A-Za-z0-9_]*)\s*\+?[:?!]?=")
_FLAG_VARS = ("MAKEFLAGS", "GNUMAKEFLAGS")


def _eval_texts(args: list[str]) -> list[str]:
    texts = []
    for a in args:
        if a.startswith("--eval="):
            texts.append(a.split("=", 1)[1])
        elif a.startswith("-E") and len(a) > 2:
            texts.append(a[2:])
    return texts


def make_set_names(args: list[str], vars_: dict[str, str]) -> set[str]:
    """Every variable name a make call sets: its VAR= words and prefix, and the NAME= words inside MAKEFLAGS,
    GNUMAKEFLAGS and --eval text."""
    names = set(vars_)
    for text in [vars_.get(flag, "") for flag in _FLAG_VARS] + _eval_texts(args):
        names.update(_ASSIGNED.findall(text))
    return names
