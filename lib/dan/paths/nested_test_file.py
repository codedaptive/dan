from collections.abc import Set as AbstractSet

from dan.paths.is_test_name import is_test_name


def is_nested_test(path: str, skip_dirs: AbstractSet[str] = frozenset()) -> bool:
    *folders, name = path.split("/")
    if not folders or not is_test_name(name):
        return False
    return not any(folder.startswith(".") or folder in skip_dirs for folder in folders)
