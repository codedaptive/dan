from functools import cache


def protected_doc_glob(prefix: str) -> str:
    """A glob of the names starting with `prefix` in any case names_protected_doc folds to it, then anything."""
    folds = _folds()
    return "".join("[" + folds[c.casefold()] + "]" for c in prefix) + "*"


@cache
def _folds() -> dict[str, str]:
    folds: dict[str, str] = {}
    for i in range(0x10000):
        folded = chr(i).casefold()
        if folded.isascii() and folded.isalpha() and len(folded) == 1:
            folds[folded] = folds.get(folded, "") + chr(i)
    return folds
