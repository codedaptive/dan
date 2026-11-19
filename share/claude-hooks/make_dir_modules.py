"""The module files a dotted `make DIR=` names (D577).

aimodel's lab Makefile runs `make zone-test-one DIR=tests.test_x`, and takes a comma
list of such names as one process per module (Q-lab-test-list (b)), so the zone guard
judges each name by the module file it stands for.
"""
from pathlib import Path


def make_dir_modules(d: str, base: str) -> list[tuple[str, Path | None]] | None:
    """Return each comma item of DIR with its module file under base, or None when DIR
    is not a list of dotted Python names.

    A dotted name has two or more identifier parts. Its module file is base/p1/.../pk.py
    for the longest prefix p1..pk that is a file (a trailing class or test name is not
    part of the path); None when no prefix is one.
    """
    items = d.split(",")
    parts = [item.split(".") for item in items]
    if not all(len(p) >= 2 and all(s.isidentifier() for s in p) for p in parts):
        return None
    return [(item, _module_file(p, Path(base))) for item, p in zip(items, parts)]


def _module_file(parts: list[str], base: Path) -> Path | None:
    for k in range(len(parts), 0, -1):
        f = base.joinpath(*parts[:k - 1], parts[k - 1] + ".py")
        if f.is_file():
            return f
    return None
