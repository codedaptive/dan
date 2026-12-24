from collections.abc import Set as AbstractSet
from fnmatch import fnmatchcase


def is_nested_test(path: str, skip_dirs: AbstractSet[str] = frozenset()) -> bool:
    *folders, name = path.split("/")
    if not folders or not (fnmatchcase(name, "test_*.py") or fnmatchcase(name, "*_test.py")):
        return False
    return not any(folder.startswith(".") or folder in skip_dirs for folder in folders)
